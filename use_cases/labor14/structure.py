"""Bind evidence to physical occurrences once, before deterministic cutting."""
from collections import defaultdict

from use_cases.labor13.stock import SCOPES
from .requests import ROLE, SPECIALIZED

FRONT_KINDS = SPECIALIZED | set(ROLE.values())
PLANES = dict(side="yz", divider="yz", end_panel="yz", back="xy", shelf="xz", tray="xz",
              slab="xz", platform="xz", worktop="xz", top="xz", bottom="xz")
AXES = {"width": "w", "height": "h", "depth": "d", "thickness": "t", "x": "w", "y": "h", "z": "d"}


def dimensions(spans, pack):
    """One measure per local extent. Source matches outrank uncited estimates, regardless of row order."""
    readings = {r[0]: r[3] for r in pack["evidence"]["readings"]}
    values, limits = defaultdict(list), defaultdict(dict)
    for row in spans:
        ref, label, reading = row["ref"], row["axis"], row["reading"]
        axis = AXES.get(label, label)
        if row["start"] and row["end"]:
            limits[ref][axis] = (row["start"], row["end"])
        mm = row["mm"] or readings.get(reading)
        if mm and mm > 0:
            # Keep the visual reading when the original literal was normalized incorrectly.
            values[ref, axis].append((mm == readings.get(reading), reading in readings, mm, reading))
    sizes = []
    for (ref, axis), candidates in sorted(values.items()):
        _, _, mm, reading = max(candidates)
        sizes.append(dict(ref=ref, axis=axis, mm=mm, reading=reading))
    return sizes, limits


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
    palette = {s["key"]: dict(s, thickness=0) for s in description["stocks"]}
    for m in description["members"]:
        if m["kind"] in {"body", "face", "interior", "back", "glazing"} and m["stock"] in palette:
            scopes.setdefault(m["kind"], m["stock"])
    sizes, limits = dimensions(model.get("spans", []), pack)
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
    appearances = list(model.get("appearances", []))
    for obs in observations:
        appearances.append({k: obs[k] for k in ("ref", "view", "contour", "box", "points")})
    return dict(product=description["product"], views=description["views"], stocks=list(palette.values()),
                members=members, sizes=sizes, links=[dict(link, qty=1) for link in model.get("links", [])],
                shared=model.get("shared", []), appearances=appearances,
                understanding=description, interpretation=spatial)
