"""Bind evidence to physical occurrences once, before deterministic cutting."""
import re
from collections import defaultdict

from use_cases.labor13.stock import SCOPES
from .measurements import assigned_extents, direction, footprint_depths, matches
from .requests import ROLE, SPECIALIZED

FRONT_KINDS = SPECIALIZED | set(ROLE.values())
PLANES = dict(side="yz", divider="yz", end_panel="yz", back="xy", shelf="xz", tray="xz",
              slab="xz", platform="xz", worktop="xz", top="xz", bottom="xz")
AXES = {"width": "w", "height": "h", "depth": "d", "thickness": "t", "x": "w", "y": "h", "z": "d"}


def dimensions(spans, pack, model=None):
    """One measure per local extent. Source matches outrank uncited estimates, regardless of row order."""
    readings = {r[0]: r[3] for r in pack["evidence"]["readings"]}
    values, limits = defaultdict(list), defaultdict(dict)
    model = model or {}
    drawings = pack.get("drawings", {})
    measured = assigned_extents(model, drawings)
    planes = {v["view"]: v["plane"] for v in model.get("projections", [])}
    depths = footprint_depths(planes, drawings)
    directions = {}
    for view, graph in drawings.items():
        for axis in "whd":
            index = direction(graph, planes.get(view), axis)
            if index is not None:
                for _, _, _, keys in graph["intervals"][index]:
                    if len(keys) == 1:
                        directions[keys[0]] = axis
    for row in spans:
        ref, label, reading = row["ref"], row["axis"], row["reading"]
        axis = AXES.get(label, label)
        if row["start"] and row["end"]:
            limits[ref][axis] = (row["start"], row["end"])
        mm = row["mm"] or readings.get(reading)
        if axis in ("w", "h", "d") and directions.get(reading, axis) != axis:
            continue
        if mm and mm > 0:
            # Keep the visual reading when the original literal was normalized incorrectly.
            values[ref, axis].append((mm == readings.get(reading), reading in readings, mm, reading))
    # One explicitly cited local measure outranks a sum covering neighbouring cells.
    # A direct plan depth remains more specific than a projection from another view.
    for (ref, axis), options in values.items():
        matched, _, mm, key = max(options)
        hits = measured.get((ref, axis), [])
        if matched and hits and (key in directions or all(h["regions"] and len(h["readings"]) > 1
                                                           for h in hits)):
            measured.pop((ref, axis))
    for row in model.get("members", []):
        ref = row["ref"]
        if row["kind"] not in {"case", "zone", "end_panel"} or (ref, "d") in measured:
            continue
        width = values.get((ref, "w"))
        keys = [max(width)[3]] if width and max(width)[0] else []
        if not keys or keys[0] not in depths:
            keys = [key for hit in measured.get((ref, "w"), []) for key in hit["readings"]]
        options = [d for k in keys for d in depths.get(k, [])]
        if options and len({d["mm"] for d in options}) == 1:
            measured[ref, "d"] = options
    sizes = []
    for ref, axis in sorted(measured.keys() | values.keys()):
        hits = measured[ref, axis]
        if hits and len({hit["mm"] for hit in hits}) == 1:
            hit = hits[0]
            keys = hit["readings"]
            sizes.append(dict(ref=ref, axis=axis, mm=hit["mm"], reading=keys[0] if len(keys) == 1 else "",
                              measurement=hit))
        elif values[ref, axis]:
            _, _, mm, reading = max(values[ref, axis])
            sizes.append(dict(ref=ref, axis=axis, mm=mm, reading=reading))
    return sizes, limits


def stock_spec(stock):
    """The board and its paint finish have separate catalog fields."""
    name = "_".join(stock["material"].lower().split())
    base = stock["base"].lower().strip().replace("_", " ")
    note = " ".join(stock[k] for k in ("material", "finish", "specification")).lower().replace("_", " ")
    if (name in {"hpl", "hpl_board", "hpl_laminate", "mdf_hpl", "hpl_mdf", "mdf", "hpl_one_sided"}
            and base in {"", "mdf", "hpl", "hpl board", "unknown", "unspecified"}
            and re.search(r"\bhpl\b", note)
            and not re.search(r"compact|two[- ]sided|double[- ]sided|both sides|plywood|particleboard", note)):
        return dict(stock, material="hpl_one_sided", base="mdf", thickness=0)
    if name in {"painted_mdf", "mdf_painted"}:
        return dict(stock, material="mdf", finish=stock["finish"] or "painted", thickness=0)
    return dict(stock, thickness=0)


def inventory(description, front, spatial, pack, route):
    """Understanding supplies stock scopes, Geometry supplies structure, Front alone owns its groups."""
    model = spatial or {}
    observations = front["observations"] if front is not None else []
    groups = {}
    for obs in observations:
        # A repeated view adds a location, never a second purchasing quantity.
        groups.setdefault(obs["ref"], obs)
    placements = {p["ref"]: p for p in model.get("placements", [])}
    scopes = {m["ref"]: m["stock"] for m in description["members"]}
    palette = {s["key"]: stock_spec(s) for s in description["stocks"]}
    for m in description["members"]:
        if m["kind"] in {"body", "face", "interior", "back", "glazing"} and m["stock"] in palette:
            scopes.setdefault(m["kind"], m["stock"])
    sizes, limits = dimensions(model.get("spans", []), pack, model)
    rows = {}
    for member in model.get("members", []):
        kind, ref = member["kind"], member["ref"]
        if not ref or ref in groups or kind == "front" or (front is not None and kind in FRONT_KINDS):
            continue
        rows[ref] = dict(member, kind=ROLE.get(kind, kind))
    # If spatial interpretation failed, retain source bodies and searched components as unsized.
    if spatial is None:
        for m in description["members"]:
            if not m["parent"] and m["kind"] not in FRONT_KINDS:
                rows[m["ref"]] = dict(ref=m["ref"], parent="", kind="assembly", source=m["stock"],
                                      qty=1, form="rect", features=[])
    # An Understanding group can describe a whole tier. Walk its owner chain
    # to the first physical member, even if Geometry collapsed that tier.
    semantic = {m["ref"]: m for m in description["members"]}
    def owner(ref):
        seen = set()
        while ref and ref not in rows and ref not in groups and ref in semantic and ref not in seen:
            seen.add(ref)
            ref = semantic[ref]["parent"]
        return ref

    for ref, obs in groups.items():
        place = placements.get(ref, {})
        kind = ROLE.get(obs["role"], obs["role"])
        parent = owner(place.get("parent") or obs["parent"])
        if parent not in rows and parent not in groups:
            parent = owner(obs["parent"]) or parent
        flags = list(obs["features"])
        if obs["motion"]:
            flags.append(obs["motion"])
        if kind == "tray":
            if "shoe_shelf_kit" in flags and "includes_slides" not in flags:
                flags.append("includes_slides")
            if "includes_slides" in flags and "purchased" not in flags:
                flags.append("purchased")
        rows[ref] = dict(ref=ref, parent=parent, kind=kind, qty=obs["qty"],
                         source=place.get("source") or (ref if ref in scopes else obs["parent"]),
                         form="rect", features=flags)

    refs = set(rows)
    # A gauge on a material is distinct from the thickness of a specific part.
    for size in sizes:
        if size["axis"] == "t" and size["ref"] in palette and size["ref"] not in refs:
            palette[size["ref"]]["thickness"] = size["mm"]
    members = []
    for ref, row in rows.items():
        kind, source = row["kind"], row["source"]
        key = scopes.get(source, source)
        if key not in palette:
            role = SCOPES.get(kind, "body" if kind == "case" else "")
            key = scopes.get(role, role)
        flags = [f for f in row["features"] if not f.startswith("no_") and f != "partitioned"]
        if kind == "fitting":
            key = "accessory:" + ref
            palette[key] = dict(key=key, material="hardware", base="", thickness=0, origin="specified",
                                finish=" ".join(f for f in flags if f not in {"fixed", "purchased"}) or source)
        if kind == "tray" and "purchased" in flags:
            key = "kit:" + ref
            palette[key] = dict(key=key, material="hardware", base="", thickness=0, origin="specified",
                                finish=palette.get(scopes.get(source, source), {}).get("finish") or "pull-out tray")
        plane = PLANES.get(kind) or route["planes"].get(kind, "xy")
        if kind not in PLANES:
            if "horizontal" in flags:
                plane = "xz"
            elif "lateral" in flags:
                plane = "yz"
        bounds = limits.get(ref, {})
        if kind == "divider" and "h" in bounds:
            # A name for the standard shell face can refer to an implicit panel.
            lower, upper = bounds["h"]
            bounds["h"] = (lower if lower in rows else "bottom", upper if upper in rows else "top")
        members.append(dict(ref=ref, parent=owner(row["parent"]), kind=kind, stock=key if key in palette else "inherit",
                            plane=plane, qty=row["qty"], front_group=ref in groups, form=row["form"] or "rect", features=flags,
                            bounds=bounds))
    # A group spanning distinct, measured bays must not use its full width once per leaf.
    faces = {m["ref"]: m for m in members if m["kind"] in {"door", "fixed_panel", "drawer_front"}
             and m["qty"] > 1 and m["form"] == "rect"}
    planes = {p["view"]: p["plane"] for p in model.get("projections", [])}
    for size in sizes:
        face, hit = faces.get(size["ref"]), size.get("measurement")
        if size["axis"] != "w" or not face or not hit:
            continue
        if len(hit["regions"]) == len(hit["readings"]) == face["qty"]:
            view = hit["view"]
            g = pack["drawings"][view]
            index = direction(g, planes[view], "w")
            widths = {ids[0]: mm for region in hit["regions"]
                      for mm, ids in matches(g, [region], index) if len(ids) == 1}
            if set(widths) == set(hit["readings"]):
                face["piece_widths"] = list(widths.values())
    appearances = list(model.get("appearances", []))
    for obs in observations:
        appearances.append({k: obs[k] for k in ("ref", "view", "contour", "box", "points")})
    return dict(product=description["product"], views=description["views"], stocks=list(palette.values()),
                members=members, sizes=sizes, links=[dict(link, qty=1) for link in model.get("links", [])],
                shared=model.get("shared", []), appearances=appearances,
                understanding=description, interpretation=spatial)
