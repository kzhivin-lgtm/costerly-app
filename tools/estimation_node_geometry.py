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
    view = views.get(vid, {}) if isinstance(vid, str) else {}
    if not view or view.get("object_id", object_id) != object_id:
        raise ValueError("Node projection belongs to a foreign view")
    ids = row.get("contour_ids", [])
    if not isinstance(ids, list) or any(not isinstance(cid, str) for cid in ids) or len(ids) != len(set(ids)):
        raise ValueError("Invalid node contour references")
    box = row.get("bbox_px")
    supplied_box = box
    valid_box = (isinstance(box, list) and len(box) == 4
                 and all(type(x) in (int, float) and isfinite(x) for x in box)
                 and 0 <= box[0] < box[2] <= view["width"] and 0 <= box[1] < box[3] <= view["height"])
    if supplied_box is not None and not valid_box:
        raise ValueError("Invalid node projection region")
    if ids:
        native = source_appearance_boxes({"appearances": {vid: ids}}, views, object_id=object_id)
        box = native[0]["bbox"]
        if valid_box:
            overlap=max(0,min(box[2],supplied_box[2])-max(box[0],supplied_box[0])) * max(0,min(box[3],supplied_box[3])-max(box[1],supplied_box[1]))
            area=(box[2]-box[0])*(box[3]-box[1])
            if overlap < .8*area:
                raise ValueError("Node contours exceed the supplied physical region")
    elif not (isinstance(box, list) and len(box) == 4
              and all(type(x) in (int, float) and isfinite(x) for x in box)
              and 0 <= box[0] < box[2] <= view["width"] and 0 <= box[1] < box[3] <= view["height"]):
        raise ValueError("Node projection region unresolved")
    return vid, view, ids, box


def projection_identity(vid, box):
    return vid, tuple(round(x, 3) for x in box)


def _measured_span(view,box,axis,ids,printed):
    from tools.estimation_block_geometry import span,bind_dimension
    ends=box[0::2] if axis=="x" else box[1::2]
    try:
        value = bind_dimension(span(view, axis, ends, "owned edge", "opposite owned edge", ids), printed)
    except ValueError:
        return None
    if not value.get("value_mm") and (calibration:=corroborated_scale(view,printed)):
        scale,anchor=calibration
        value={**value,"value_mm":round((ends[1]-ends[0])*scale/5)*5,"sources":[anchor],"method":"scaled_projection"}
    return value.get("value_mm")


def physical_axis_mapping(row,node,view,box,ids,printed,*,accepted=None):
    """Resolve local physical axes from agreeing spans, not a view-name ban."""
    known={axis:value.get("value_mm") for axis,value in node.get("measurements",{}).items()
           if value.get("value_mm") and value.get("method") not in {"unresolved","construction_assumption"}}
    known.update({axis:value["mm"] for axis,value in (accepted or {}).items() if value.get("mm")})
    known.update(node.get("source_bound_axes",{}))
    projection=view.get("projection")
    if projection=="Top view":
        values={axis:_measured_span(view,box,axis,ids,printed) for axis in ("x","y")}
        for physical in ("width","depth"):
            if not known.get(physical):continue
            matches=[axis for axis,mm in values.items() if mm and abs(mm-known[physical])<=max(10,.08*known[physical])]
            if len(matches)==1:
                axis=matches[0];other="y" if axis=="x" else "x"
                return {axis:physical,other:"depth" if physical=="width" else "width"}
            if len(matches)==2 and abs(values["x"]-values["y"])<=max(5,.03*values["x"]):
                return {"x":"width","y":"depth"}  # Equal plan axes commute.
        return {}
    result={"y":"height"}
    value=_measured_span(view,box,"x",ids,printed)
    supported=[axis for axis in ("width","depth") if known.get(axis) and value
               and abs(value-known[axis])<=max(10,.08*known[axis])]
    if len(supported)==1:result["x"]=supported[0]
    elif projection in {"Front elevation","Rear view"}:result["x"]="width"
    elif projection in {"Side view","Section"} and node.get("object_casework_count",1)==1:
        result["x"]="depth"
    # An unresolved local horizontal correspondence does not erase known height.
    return result


def source_axis_binding(size, axis, rows, node, views, printed, *, object_id, block_id, claimed):
    """A bare normalized numeral can prove an axis through its dimension span.

    Source-ID/value/unit verification has already run. Here the source line's
    extension endpoints must agree with this node's owned appearance. Ordinary
    drawings do not have to print words such as width/depth beside the numeral.
    """
    anchor=size.get("normalized_dimension_anchor",{})
    vid=anchor.get("view_id");view=views.get(vid,{})
    source_axis=anchor.get("axis");bounds=anchor.get("bounds")
    if (not view or view.get("object_id",object_id)!=object_id or source_axis not in {"x","y"}
            or not isinstance(bounds,(list,tuple)) or len(bounds)!=2):return None
    for row in rows:
        if not isinstance(row, dict) or row.get("view_id") != vid:
            continue
        try:
            _, _, ids, box = projection_source(row, views, object_id=object_id)
        except ValueError:
            continue
        identity = projection_identity(vid, box)
        if claimed.get(identity, (object_id, block_id)) != (object_id, block_id):
            continue
        mapping = physical_axis_mapping(row, node, view, box, ids, printed)
        # A sideways return may expose its longitudinal width in a Side view.
        if (source_axis=="x" and axis=="width" and view.get("projection") in {"Side view","Section"}
                and row.get("horizontal_axis")=="width"):
            mapping={**mapping,"x":"width"}
        if mapping.get(source_axis)!=axis:continue
        extent=view["width" if source_axis=="x" else "height"]
        lo,hi=sorted(float(v)*extent/1000 for v in bounds)
        ends=box[0::2] if source_axis=="x" else box[1::2]
        line_span=hi-lo;region_span=ends[1]-ends[0]
        tolerance=max(4,.15*max(line_span,region_span))
        if line_span<=0 or region_span<=0 or max(abs(lo-ends[0]),abs(hi-ends[1]))>tolerance:continue
        return {"method":"normalized_dimension_line_on_owned_region","view_id":vid,
                "physical_axis":axis,"drawing_axis":source_axis,"line_endpoints_px":[lo,hi],
                "region_endpoints_px":list(ends),"contour_ids":ids,"bbox_px":list(box),
                "reason":"Retained dimension endpoints match the owned physical span; no axis word is required."}
    return None


def bind_node_projections(rows, node, views, printed, *, object_id, block_id, claimed):
    from tools.estimation_block_geometry import span, bind_dimension

    if not isinstance(rows, list):
        raise ValueError("Invalid node projection bindings")
    accepted, rejected = {}, []
    proposals = {}
    order={"Front elevation":0,"Rear view":0,"Top view":1,"Side view":2,"Section":2}
    def projection_order(row):
        vid = row.get("view_id") if isinstance(row, dict) else None
        view = views.get(vid, {}) if isinstance(vid, str) else {}
        return order.get(view.get("projection"), 3)

    for row in sorted(rows, key=projection_order):
        try:
            vid, view, ids, box = projection_source(row, views, object_id=object_id)
        except ValueError as exc:
            rejected.append({"reason": "invalid_node_projection", "detail": str(exc)})
            continue
        if view.get("projection") not in ORTHOGRAPHIC:
            rejected.append({"reason": "node_projection_is_not_orthographic", "view_id": vid})
            continue
        horizontal = row.get("horizontal_axis")
        if horizontal not in ("width", "depth"):
            rejected.append({"reason": "invalid_physical_horizontal_axis", "view_id": vid})
            continue
        identity = projection_identity(vid, box)
        if identity in claimed and claimed[identity] != (object_id, block_id):
            rejected.append({"reason": "node_projection_has_multiple_owners", "view_id": vid})
            continue
        claimed[identity] = object_id,block_id
        mapping = physical_axis_mapping(row, node, view, box, ids, printed,
                                        accepted=accepted)
        if not any(axis in node["missing_axes"] for axis in mapping.values()):
            rejected.append({"reason": "physical_axis_correspondence_unresolved", "view_id": vid})
            continue
        if mapping.get("x") and mapping["x"] != horizontal:
            rejected.append({"reason": "proposed_horizontal_axis_corrected", "view_id": vid,
                             "axis": horizontal, "measured_axis": mapping["x"]})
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
            refs = [source.get("source_id") for source in measurement.get("sources",()) if source.get("source_id")]
            reading = {"mm":value,"basis":"construction_assumption","refs":refs,
                "policy":"critical_geometry_v1","owner":{"object_id":object_id,"block_id":block_id,"axis":physical},
                "reason":"Measured source extent of the selected same-node orthographic counterpart; cross-view assignment is preliminary.",
                "projection_measurement":deepcopy(measurement),"projection_binding":{"view_id":vid,"contour_ids":ids,
                    "bbox_px":list(box),"horizontal_axis":mapping.get("x") or horizontal}}
            options = proposals.setdefault(physical, [])
            options.append(reading)
            # A printed span outranks a scale estimate. Disagreeing readings
            # with the same basis leave the axis open for the existing review.
            printed_options = [option for option in options
                               if option["projection_measurement"]["method"] == "printed_dimension"]
            best = printed_options or options
            first = best[0]["mm"]
            if any(abs(option["mm"] - first) > max(5, .03 * first) for option in best[1:]):
                accepted.pop(physical, None)
                rejected.append({"reason": "conflicting_node_projections", "axis": physical,
                                 "values_mm": [option["mm"] for option in best]})
            else:
                accepted[physical] = best[0]
    return accepted,rejected
