"""Adapters for the existing immutable calculation registry and overlay publisher."""
from copy import deepcopy
import json


def accepted(resolved, bill, front, packet, oid):
    readings = packet["readings"]
    obj = bill["objects"][oid]
    calc = []
    for block in [*obj["blocks"], *obj["shared_parts"]]:
        rows = []
        for part in block["parts"]:
            values = deepcopy(part["dimensions"])
            for dim in values.values():
                refs = list(dim.get("refs", ()))
                for ref in list(refs):
                    key = ref.removeprefix("measurement:")
                    if source := readings.get(key, {}).get("source_id"):
                        refs.append("measurement:" + source)
                dim["refs"] = list(dict.fromkeys(refs))
            rows.append(dict(role=part["role"], instance_ref=part.get("instance_ref"),
                             dimensions=values, worktop_outline=part.get("worktop_outline") or {}))
        calc.append(dict(block_id=block.get("block_id") or block.get("id"), parts=rows))
    risks = []
    for bid, block in resolved["blocks"].items():
        for axis, value in block.get("envelope", {}).items():
            if value.get("basis") in ("construction_assumption","assumed","estimated") or value.get("reason"):
                risks.append([bid,axis,value.get("mm"),str(value.get("reason",""))[:100]])
    # Render-only root footprints are approximate overlay evidence, never cut dimensions.
    fallback = {}
    for bid,block in resolved["blocks"].items():
        if block["outlines"] or len(block["roots"])!=1:
            continue
        root = block["roots"][0]
        if sum(root in b["roots"] for b in resolved["blocks"].values())!=1:
            continue
        element = packet["elements"].get(root,{})
        if element.get("scope")=="make":
            fallback[bid] = element.get("evidence",{}).get("outlines",[])
    return dict(blocks=calc, fallback=fallback, outlines={k:b["outlines"] for k,b in resolved["blocks"].items()},
                front=front, risks=risks)


def _box(box, frame, region, view):
    if not box or not frame:
        return
    x,y,r,b = [n / frame[k] for n,k in zip(box, ("width","height")*2)]
    for _ in range(region.get("rotate",0)//90):
        x,y,r,b = y,1-r,b,1-x
    if 0 <= x < r <= 1.01 and 0 <= y < b <= 1.01:
        return [min(1,n)*view[k] for n,k in zip((x,y,r,b),("width","height")*2)]


def publish_inputs(records, batch, output):
    result = dict(objects={},islands={},understanding={})
    views = []
    for oid,(_,item,row) in records.items():
        data = item["_accepted"]
        front = data["front"]
        faces, blocks = [], {}
        for vid,region in batch[oid]["meta"]["crop_frames"].items():
            w,h = region["source_size"]
            a,b,c,d = region["frame"]
            view = dict(object_id=oid,view_id=vid,page=region["page"],candidates=[],
                        bbox_normalized=[a/w,b/h,c/w,d/h],width=1100,height=round(1100*(d-b)/(c-a)))
            views.append(view)
            result["islands"][vid] = front["view_roles"].get(vid)
            frame = front["frames"].get(vid)
            for fid,link in item["objects"][oid]["field_links"].items():
                if link["view"] != vid:
                    continue
                if box := _box(front["placements"].get(fid),frame,region,view):
                    faces.append(dict(view_id=vid,bbox_px=box,role=link["role"],candidate_id=fid))
            # Keep the same two downloadable layers. Supplemental components
            # are drawn only when they reached a bill, never a rejected guess.
            seen = set()
            for component in item["objects"][oid].get("labor95_front",{}).get("observations",[]):
                if (component["view"]!=vid or component["status"]!="component" or not component.get("part_ids")
                        or component["role"] not in ("mirror","glass_shelf","glass_panel","glass_box",
                                                    "support_leg","internal_shelf","plinth","partition")):
                    continue
                key = (component["role"],tuple(component["box"]))
                if key in seen:
                    continue
                seen.add(key)
                if box := _box(component["box"],frame,region,view):
                    faces.append(dict(view_id=vid,bbox_px=box,role=component["role"],
                                      candidate_id="component-"+str(component["index"])))
            for bid,outlines in data["outlines"].items():
                if box := _box(outlines.get(vid),frame,region,view):
                    blocks.setdefault(bid,[]).append(dict(view_id=vid,bbox=box))
            for bid,regions in data["fallback"].items():
                for observed in regions:
                    if observed["view"]==vid:
                        box = _box(observed["box"],dict(width=1000,height=1000),region,view)
                        if box:
                            blocks.setdefault(bid,[]).append(dict(view_id=vid,bbox=box))
        if batch[oid]["meta"]["crop_frames"]:
            result["understanding"][oid] = dict(name=row["input_payload"]["object"]["object_name"])
            result["objects"][oid] = dict(front=dict(faces=faces),
                planner=dict(blocks=[dict(id=k,appearances=v) for k,v in blocks.items()]))
    if result["objects"]:
        geometry = output / "geometry"
        geometry.mkdir(parents=True,exist_ok=True)
        (geometry / "estimation-offline-all-islands-evidence.json").write_text(
            json.dumps(dict(documents=dict(document=views))))
        (output / "result.json").write_text(json.dumps(result))
