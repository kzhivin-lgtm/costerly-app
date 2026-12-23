"""Map upright crop coordinates back to the existing source-page PDF renderer."""
import json
from .shapes import path_for
from use_cases.estimation_source_images import overlay_box


def legend_role(obs):
    role = obs["role"]
    if role == "door" and obs["motion"] in {"hinged", "lift_up"}:
        return "hinged_door" if obs["motion"] == "hinged" else "lift_up"
    return {"tray": "pull_out_shelf", "leg": "support_leg", "shelf": "fixed_open_shelf",
            "divider": "partition", "glass": "glass_panel"}.get(role, role)


def write(output, packs, objects):
    views = []
    result = dict(objects={}, islands={}, understanding={})
    for oid, pack in packs.items():
        item = objects[oid]
        outlines = {m["view"]: (m.get("front") or {}).get("outlines", {}) for m in pack["media"]}
        faces = []
        blocks = {b["id"]: dict(id=b["id"], appearances=[], envelopes={}) for b in item["blocks"]}
        # Geometry locates nested panels as well as whole cases. Keep those
        # paths separate from case envelopes and moving components.
        represented = {b["element_id"] for b in item["blocks"]} | {m["ref"] for m in item["front_observations"]}
        panels = {p["element_id"]: p["role"] for p in item["parts"]
                  if p["unit"] == "panel" and p["element_id"] not in represented}
        inventory = item.get("physical_inventory", {})
        for vid, frame in pack["frames"].items():
            w, h = frame["source_size"]
            a, b, c, d = frame["frame"]
            view = dict(object_id=oid, view_id=vid, page=frame["page"], candidates=[],
                        keep_block_frame=True, part_outlines=[],
                        bbox_normalized=[a / w, b / h, c / w, d / h], width=1100, height=round(1100*(d - b) / (c - a)))
            views.append(view)
            result["islands"][vid] = "Selected view"

            def source(mark):
                path = []
                for x, y in path_for(mark, outlines):
                    for _ in range(frame.get("rotate", 0) // 90):
                        x, y = y, 1000 - x
                    path.append([x*view["width"] / 1000, y*view["height"] / 1000])
                box = mark.get("box", [])
                rect = overlay_box(box, dict(width=1000, height=1000), frame, view) if len(box) == 4 else None
                return path, rect

            for obs in item["front_observations"]:
                if obs["view"] != vid:
                    continue
                path, box = source(obs)
                tag = f"F{len(faces)}"
                if len(path) >= 3:
                    view["candidates"].append(dict(id=tag, polygon=path))
                if len(path) >= 3 or box:
                    faces.append(dict(view_id=vid, role=legend_role(obs), candidate_id=tag, bbox_px=box))
            for mark in inventory.get("appearances", ()):
                ref = mark["ref"]
                if mark["view"] != vid or ref not in panels:
                    continue
                path, _ = source(mark)
                # One box may locate an entire group. It is not a cut contour.
                outline = dict(ref=ref, role=panels[ref], polygon=path)
                if len(path) >= 3 and outline not in view["part_outlines"]:
                    view["part_outlines"].append(outline)
            for block in item["blocks"]:
                target = blocks[block["id"]]
                polygons = []
                for mark in block["appearances"]:
                    if mark["view"] == vid:
                        path, box = source(mark)
                        if len(path) >= 3 and path not in polygons:
                            polygons.append(path)
                        elif box and len(path) < 3:
                            appearance = dict(view_id=vid, bbox=box)
                            if appearance not in target["appearances"]:
                                target["appearances"].append(appearance)
                if polygons:
                    target["envelopes"][vid] = dict(polygons_px=polygons)
        result["objects"][oid] = dict(front=dict(faces=faces), planner=dict(blocks=list(blocks.values())))
        result["understanding"][oid] = dict(name=pack["card"]["object_name"])
    folder = output / "geometry"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "estimation-offline-all-islands-evidence.json").write_text(
        json.dumps(dict(documents=dict(document=views))))
    (output / "result.json").write_text(json.dumps(result))
