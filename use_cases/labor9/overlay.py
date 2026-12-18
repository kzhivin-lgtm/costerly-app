"""Render a selected crop in its own pixel coordinates, using Calculation styles."""
import base64

import pymupdf

from use_cases.estimation_overlay_pdf import _COLORS, _FRONT_STYLES, _draw_ring, _rectangle, _rgb


def draw(media, stages, layer):
    view = media["view"]
    front = stages["front"]
    legend = {}
    with pymupdf.open() as doc:
        png = base64.b64decode(media["png"], validate=True)
        pix = pymupdf.Pixmap(png)
        page = doc.new_page(width=pix.width, height=pix.height)
        page.insert_image(page.rect, stream=png)
        frame = dict(width=pix.width, height=pix.height)

        def mark(box, label, color, approximate=False):
            polygon = _rectangle(box, frame)
            if polygon:
                _draw_ring(page, polygon, _rgb(color), width=2, approximate=approximate, fill=True)
                legend[label] = color

        if layer == "Blocks":
            for i, (name, block) in enumerate(stages["blocks"]["blocks"].items()):
                region = block["outlines"].get(view, {})
                if region.get("unit") == "package_pixels":
                    for box in region.get("regions") or [region.get("box")]:
                        mark(box, name, _COLORS[i % len(_COLORS)])
        else:
            interior = layer == "Interior"
            for fid, box in front["placements"].items():
                field = front["fields"][fid]
                level = front["separation"]["fields"][fid]["layer"]
                if field["view"] != view or (level == "Interior") != interior:
                    continue
                kind = front["classification"][fid]
                role = kind["role"]
                style = "fixed_open_shelf" if role == "open_shelf" else role
                label, color = _FRONT_STYLES.get(style, (role.replace("_", " "), "#59636F"))
                mark(box, label, color, kind["role_status"] == "assumed")
            if interior:
                for i, obs in enumerate(front["separation"]["observations"]):
                    if obs["view"] != view or obs["unit"] != "package_pixels" or obs["layer"] != "Interior":
                        continue
                    roles = front["contents"]["observations"]
                    role = roles.get(str(i), roles.get(i, obs))
                    mark(obs.get("box"), role["role"], "#007495", role["status"] == "assumed")
                for zone in front["contents"]["zones"]:
                    if zone["view"] != view or zone["unit"] != "package_pixels":
                        continue
                    if zone["role"] == "partition_axis":
                        y, end = zone["span"]
                        page.draw_line((zone["x"], y), (zone["x"], end), color=_rgb("#633DB6"),
                                       width=2, dashes="[6 4] 0")
                        legend["Partition axis"] = "#633DB6"
                    else:
                        mark(zone.get("box"), zone["role"], "#11735D", zone["status"] == "assumed")
        if layer != "Interior":
            for row in front["overlaps"]:
                if row["view"] == view and row["action"] == "frame_opening":
                    mark(row["opening"], "Service opening", "#DA421E", True)
        return page.get_pixmap().tobytes("png"), legend
