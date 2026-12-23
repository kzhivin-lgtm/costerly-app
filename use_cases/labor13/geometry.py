"""Physical decomposition. All dimensions are in mm, counts per unit ordered."""
from collections import Counter, defaultdict

from .members import collect, FACES, FITTINGS
from .kits import fitting_role, kit
from .shapes import measure, run_length
from .stock import Stocks

ROLES = dict(door="door_front", side="carcass_side", top="carcass_top", bottom="carcass_bottom",
             back="carcass_back", divider="carcass_divider", shelf="cabinet_shelf", tray="pull_out_shelf",
             plinth="plinth_front", slab="tabletop", worktop="tabletop", glass="glass_panel",
             mirror="mirror_glass")
GROUPS = {"assembly", "run", "zone", "stack", "opening", "group"}
PLANES = {"xy": ("w", "h"), "xz": ("w", "d"), "yz": ("d", "h"), "local": ("l", "b")}


def amount(m):
    return max(1, m["qty"])


def split(children, axis, span, *, tiers=None):
    used = remaining = 0
    for c in children:
        # Repeated side-by-side leaves occupy just one vertical level.
        count = amount(c) if tiers is None and not c.get("piece_widths") else 1
        size = c["sizes"].get(axis) or (tiers or {}).get(c["ref"])
        if size:
            used += size * count
        else:
            remaining += count
    return (span - used) / remaining if remaining and span > used else span


def bays(children, by_kind, kind, flags, inside, divider, *, explicit_only=False):
    """Keep vertical tiers independent. A shared upright occupies space only once."""
    zones = by_kind["zone"]
    heights = sum("h" in c["sizes"] for c in zones)
    if kind == "stack" or (len(zones) > 1 and heights and not any("w" in c["sizes"] for c in zones)
                           and (heights == len(zones) or "partitioned" not in flags)):
        return [], 0, 0
    banks = [c for c in children if c["kind"] in {"stack", "zone"}
             and any(d["kind"] == "drawer" for d in c["children"])]
    across = banks if not explicit_only and sum(map(amount, banks)) > 1 else zones
    count = sum(map(amount, across))
    existing = by_kind["divider"]
    extra = 0
    if not explicit_only and kind == "case" and ("partitioned" in flags or (banks and banks == across)):
        extra = max(0, count - 1 - sum(map(amount, existing)))
    used = sum(c["resolved"].thickness*amount(c) for c in existing) + extra*divider.thickness
    return across, extra, max(0, inside - used)


def subtract_openings(shape, member, openings, members, gaps):
    holes = {link["target"] for link in member["relations"]["cutout"]}
    holes.update(c["ref"] for c in openings)
    for key in sorted(holes):
        opening = members[key]
        if "recess" in opening["features"]:
            continue
        v = opening["sizes"]
        hole = measure(opening["form"], v, v.get("l") or v.get("w"),
                       v.get("b") or v.get("h") or v.get("d"), opening["path"])
        if hole and hole["area_m2"] < shape["area_m2"]:
            shape["area_m2"] = round(shape["area_m2"] - hole["area_m2"], 9)
            shape["edge_m"] += hole["edge_m"]
            shape.setdefault("holes", []).append(hole)
        else:
            gaps.append(dict(element=member["ref"], reason="Unresolved opening"))


def projection(m):
    """Upright coordinates local to one view. Prefer the contour over a box."""
    if m["path"]:
        xs, ys = zip(*m["path"])
        return m["path_view"], (min(xs), min(ys), max(xs), max(ys))
    for mark in m["marks"]:
        if len(mark["box"]) == 4:
            return mark["view"], mark["box"]
    return None, ()


def tier_heights(leaves, boxes):
    """Share a measured height across a continuous tier. A local recess stays local."""
    heights = {}
    for c in leaves:
        if "h" not in c["sizes"]:
            continue
        _, top, _, bottom = boxes[c["ref"]]
        peers = {key: (a, b) for key, (_, a, _, b) in boxes.items() if a < bottom and b > top}
        if all(edges == (top, bottom) for edges in peers.values()):
            heights.update(dict.fromkeys(peers, c["sizes"]["h"]))
    return heights


def face_layout(leaves, host, members, pack, width, height):
    """Divide each measured span only among neighbours at the same level."""
    if not leaves:
        return {}
    locations = [projection(c) for c in leaves]
    view = locations[0][0]
    if not view or any(v != view or b[2] <= b[0] or b[3] <= b[1] for v, b in locations):
        return {}
    boxes = {c["ref"]: b for c, (_, b) in zip(leaves, locations)}
    left, top = min(b[0] for b in boxes.values()), min(b[1] for b in boxes.values())
    right, bottom = max(b[2] for b in boxes.values()), max(b[3] for b in boxes.values())

    # A facade can span adjoining shells. Use the projection to choose between
    # measured spans, never as a source of new millimetre dimensions.
    spans = [width]
    frame = next((im.get("front") for im in pack["media"] if im["view"] == view), None)
    # A single field has no split. Keep its owner's span even in a multi-body assembly.
    if len(leaves) > 1 and frame and height:
        fw, fh = frame["size"]
        estimate = height * fw / fh * (right - left) / (bottom - top)
        node = host
        while node:
            cases = []
            if node["kind"] in {"assembly", "run"}:
                cases = [c for c in node["children"] if c["kind"] == "case"]
            elif node.get("adjacent"):
                cases = [node] + [members[key] for key in node["adjacent"]]
                positions = [projection(c) for c in cases]
                if all(v == view for v, _ in positions):
                    cases.sort(key=lambda c: projection(c)[1][0])
                else:
                    cases = []
            widths = [c["sizes"].get("w") for c in cases]
            if len(widths) > 1 and all(widths) and abs(sum(widths) - estimate) < abs(sum(spans) - estimate):
                spans = widths
            node = members.get(node["parent"])

    # A horizontal cut through a row sees each column once, including a tall
    # neighbour that continues into the row below.
    columns = defaultdict(list)
    for c in leaves:
        x0, _, x1, _ = boxes[c["ref"]]
        x = ((x0 + x1) / 2 - left) * sum(spans) / (right - left)
        index = next(i for i in range(len(spans)) if x <= sum(spans[:i+1]))
        columns[index].append(c)

    tiers = tier_heights(leaves, boxes)
    # Two rectangular leaves can share an exactly aligned tier even if
    # the traced edges of their contours differ. Do not resize the outlines.
    aligned = {m["ref"]: a["box"] for m in leaves if m["form"] == "rect"
               for a in m["marks"] if a["view"] == view and len(a["box"]) == 4}
    if len(aligned) == len(leaves):
        tiers.update(tier_heights(leaves, aligned))
    result = {}
    for index, group in columns.items():
        for c in group:
            key = c["ref"]
            x0, y0, x1, y1 = boxes[key]
            row = [p for p in group if boxes[p["ref"]][1] <= (y0 + y1) / 2 < boxes[p["ref"]][3]]
            column = [p for p in group if boxes[p["ref"]][0] <= (x0 + x1) / 2 < boxes[p["ref"]][2]]
            rise = tiers.get(key) or split(column, "h", height, tiers=tiers)
            result[key] = split(row, "w", spans[index]), rise
    return result


def supported_dimensions(member, members, stocks, height, width, depth):
    """Read supporting faces once, after the actual sheet gauges have been resolved."""
    bounds = member["bounds"]
    parent = members.get(member["parent"])
    if not parent:
        return height, width, depth
    dims = {"h": height, "w": width, "d": depth}
    if member["kind"] == "divider" and "h" not in bounds:
        bounds = dict(bounds, h=("bottom", "top"))
    for axis, pair in bounds.items():
        if axis not in dims or axis in member["sizes"]:
            continue
        if axis == "w" and member["kind"] in {"shelf", "tray", "top", "bottom"}:
            continue  # The parent has already resolved the clear span for these members.
        for label in pair:
            face = label.split(".")[0]
            if face in members:
                support = members[face]
            elif face in {"bottom", "top", "left", "right"}:
                role = "side" if face in {"left", "right"} else face
                support = next((c for c in parent["children"] if c["kind"] == role), None)
                if not support:
                    dims[axis] -= stocks.resolve(parent, role).thickness
                    continue
            else:
                continue
            dims[axis] -= support["resolved"].thickness
    return tuple(dims[k] if dims[k] > 0 else v for k, v in zip("hwd", (height, width, depth)))


def solve(doc, front, route, pack, shared):
    spatial = "interpretation" in doc
    gaps = []
    members, roots = collect(doc, front, pack, gaps)
    stocks = Stocks(doc, roots)
    for m in members.values():
        m["resolved"] = stocks.resolve(m)
    blocks, cuts, links = [], [], {}
    counts = defaultdict(Counter)
    tracks, drivers = set(), set()
    supplied_drivers = {m["parent"] for m in members.values() if m["kind"] == "driver"}
    oid = pack["card"]["object_id"]

    def expand(m, envelope, copies, block=None, owner="", inherited_span=0):
        ref, k, sizes, flags = m["ref"], m["kind"], m["sizes"], m["features"]
        children = m["children"]
        incoming = shared.get(ref, {})
        duplicate = incoming and incoming["owner"] != oid
        if incoming.get("suspended"):
            flags.add("wall_hung")
        w, h, d = (sizes.get(axis) or v for axis, v in zip("whd", envelope))
        if spatial:
            # A continuous side can use the common height of adjacent cases.
            # Never stretch shorter cases or propagate across different levels.
            if k in {"assembly", "run"} and not h:
                heights = {c["sizes"].get("h") for c in children if c["kind"] == "case"}
                if len(heights) == 1:
                    h = heights.pop() or 0
            # Bounds on an unmeasured panel identify its supports, not another gross cut size.
            h, w, d = supported_dimensions(m, members, stocks, h, w, d)
            if k in {"slab", "platform", "worktop"}:
                h = sizes.get("profile") or sizes.get("h") or m["resolved"].thickness
                d = d or sizes.get("b")
                w = w or sizes.get("l")
        n = amount(m)
        qty = n if m.get("front_group") else copies*n
        stock = m["resolved"]
        t = stock.thickness
        if k == "zone" and h:
            # A stated face height can exclude a local floor recess.
            void = max((c["sizes"].get("h", 0) for c in children if "recess" in c["features"]), default=0)
            if void and h + void == envelope[1]:
                h = envelope[1]
        parent_kind = members[owner]["kind"] if owner else ""
        separate_top = k in {"slab", "worktop"} and (not owner or parent_kind in GROUPS)
        if k == "case" or separate_top or (not block and k in {"assembly", "run", "stack", "drawer"}):
            block = f"B{len(blocks)+1:03d}"
            blocks.append(dict(id=block, name=k, element_id=ref, basis="cabinet_kit" if k == "case" else k,
                               quantity=qty, source_refs=m["refs"], appearances=m["marks"],
                               envelope={axis: dict(mm=value or None, basis="inventory", refs=m["refs"])
                                         for axis, value in zip(("width", "height", "depth"), (w, h, d))}))
        block = block or "unit"
        links[ref] = dict(block_id=block, part_ids=[], children=[c["ref"] for c in children],
                          kind=k, quantity=qty, parent=m["parent"], status="group")
        if incoming:
            links[ref]["shell_owner"] = incoming["owner"]
        if k == "opening":
            links[ref]["status"] = "void"
            # The void consumes no stock. Its inserts and lining are physical members.
            for child in children:
                expand(child, (w, h, d), qty, block, ref, w)
            return
        by_kind = defaultdict(list)
        for child in children:
            by_kind[child["kind"]].append(child)
        explicit = set(by_kind) | set(incoming.get("explicit", {}))
        if m.get("partial_back"):
            explicit.add("back")
        if m.get("shared_back"):
            links[ref]["status"] = "shared_back"
        if owner in shared and shared[owner]["explicit"].get(k, oid) != oid:
            links[ref]["status"] = "shared"
            return
        if not owner and k in {"shelf", "hanging_shelf"} and route["suspended"]:
            flags.add("wall_hung")
        allowance = kit(m)
        if k in FITTINGS and not m["qty"] and owner:
            qty = copies * kit(members[owner]).get(k, 1)

        def emit(role, length=0, breadth=0, count=1, material=stock, *, shape=False, unit="panel",
                 total=None):
            if count <= 0:
                return
            q = total if total is not None else qty*count
            dims = {}
            if unit == "panel":
                dims = measure(m["form"] if shape else "rect", sizes if shape else {}, length, breadth, m["path"])
                if not dims:
                    gaps.append(dict(element=ref, reason=f"Missing span for {role}"))
                elif shape:
                    subtract_openings(dims, m, by_kind["opening"], members, gaps)
            elif length:
                dims["length_mm"] = length
            elif unit == "m":
                gaps.append(dict(element=ref, reason=f"Missing length for {role}"))
            if role != "hinge":
                counts[block][role] += q
            layers = next((int(x[7:]) for x in flags if x.startswith("layers:") and x[7:].isdigit()
                           and len(x) < 11), 1) if shape else 1
            cuts.append(dict(role=role, block=block, ref=ref, count=q, material=material, unit=unit,
                             shape=dims, layers=max(1, layers), refs=m["refs"], stated=sizes))

        def fitting(kind, count=1, total=None):
            role = fitting_role(kind, k if kind != k else parent_kind)
            length = 0
            if kind in {"rail", "led_strip", "profile", "track"}:
                # An internal rail spans the clear opening. A stated cut length
                # (l or developed) still takes precedence in run_length.
                gross = spatial and w == envelope[0] and inside < w
                span = inside if kind == "rail" and ("w" not in sizes or gross) else w
                length = run_length(m, span, h, d)
            if kind == "track" and k != kind:
                key = owner or ref
                if key in tracks:
                    return
                tracks.add(key)
                total = copies
            if kind == "driver" and k != kind:
                if owner in drivers or owner in supplied_drivers:
                    return
                drivers.add(owner)
                total = copies
            unit = "set" if kind in {"track", "mount"} else "piece"
            if kind in {"led_strip", "profile"}:
                unit = "m"
            material = stock if kind == k else stocks.for_role(kind, stock)
            emit(role, length, material=material, count=count, total=total, unit=unit)

        # A face split describes leaves only. Structural supports come from the body.
        inside = inherited_span or w
        if spatial and k == "drawer" and sizes.get("w") and envelope[0] and w < envelope[0]:
            # A bank can hold adjacent drawers. Carry only this drawer's share
            # of the opening through to the box ends and bottom.
            inside = inherited_span * w / envelope[0] if inherited_span else w
        if k == "case":
            sides = by_kind["side"]
            side_stock = stocks.resolve(m, "side")
            missing_sides = max(0, 2 - sum(map(amount, sides)))
            used = sum(c["resolved"].thickness * amount(c) for c in sides)
            clear = w - used - missing_sides * side_stock.thickness
            inside = clear if clear > 0 else w
        supports = [link for rel in ("left_support", "right_support") for link in m["relations"][rel]]
        if supports and w:
            inside = w - sum(members[x["target"]]["resolved"].thickness for x in supports)
        across, extra, total_clear = [], 0, inside
        if by_kind["zone"] or by_kind["stack"] or by_kind["divider"]:
            divider = stocks.resolve(m, "divider")
            across, extra, total_clear = bays(children, by_kind, k, flags, inside, divider, explicit_only=spatial)
        if k == "case" and not duplicate:
            counts[block]["case"] += qty
            emit("carcass_side", h, d, missing_sides, side_stock)
            for kind in ("top", "bottom", "back"):
                apertures = [c for c in by_kind["opening"] if "through_" + kind in c["features"]]
                if spatial and any(not c["sizes"] for c in apertures):
                    continue
                if kind not in explicit and "no_" + kind not in flags:
                    a, b = (h, w) if kind == "back" else (inside, d)
                    emit(ROLES[kind], a, b, material=stocks.resolve(m, kind))
                    if spatial and apertures and cuts[-1]["shape"]:
                        subtract_openings(cuts[-1]["shape"], m, apertures, members, gaps)
            if extra and "divider" not in incoming.get("explicit", {}):
                top_bottom = sum((by_kind[side][0]["resolved"].thickness if by_kind[side]
                                  else stocks.resolve(m, side).thickness)
                                 for side in ("top", "bottom") if "no_" + side not in flags)
                emit("carcass_divider", max(0, h - top_bottom), d, extra, divider)
        elif k == "drawer":
            # Separate measured bays share neither their face nor their box width.
            widths = Counter(m["piece_widths"]) if m.get("piece_widths") else {w: qty}
            if "drawer_front" not in explicit and "internal" not in flags:
                for width, units in widths.items():
                    emit("drawer_front", h, width, total=units)
            if "purchased" in flags:
                emit("drawer_kit", unit="set", material=stocks.for_role("hardware", stock))
            else:
                counts[block]["drawer"] += qty
                # A placement zone can carry the front finish. The box belongs to the carcass.
                shell = members.get(m["scope"]) if spatial else None
                if shell and shell["kind"] == "case":
                    body = shell["resolved"]
                else:
                    body = members[owner]["resolved"] if owner else stocks.body
                box = stocks.resolve(dict(m, stock_value=body), "drawer_box")
                depth, rise = max(0, d - 50), max(0, h - 40)
                emit("drawer_box_side", depth, rise, 2 - sum(map(amount, by_kind["side"])), box)
                ends = 1 if "integral_front" in flags else 2
                ends -= sum(map(amount, by_kind["back"]))
                for width, units in widths.items():
                    clear = inside
                    if m.get("piece_widths") and envelope[0]:
                        clear = (inherited_span or envelope[0]) * width / envelope[0]
                    if ends > 0:
                        emit("drawer_box_end", max(0, clear - 60), rise, material=box, total=ends * units)
                    if "bottom" not in explicit:
                        emit("drawer_box_bottom", depth, max(0, clear - 60),
                             material=stocks.resolve(m, "drawer_bottom"), total=units)
        elif k in FITTINGS:
            fitting(k)
            if k == "hinge" and owner and not m["qty"] and "lift_up" not in members[owner]["features"]:
                cuts[-1]["leaf_height"] = envelope[1]
        elif stock.material == "hardware" and k not in GROUPS and k != "case":
            emit(ROLES.get(k, k), sizes.get("l") or inside, unit="set" if "purchased" in flags else "piece")
            if "includes_slides" in flags:
                cuts[-1]["includes"] = {fitting_role("slide", k): 2}
                counts[block][fitting_role("slide", k)] += 2*qty
        elif k not in GROUPS and k != "case" and not m.get("shared_back"):
            role = ROLES.get(k, k)
            if k == "door":
                if "fixed" in flags:
                    role = "fixed_panel"
                elif "lift_up" in flags:
                    role = "lift_up_front"
            if parent_kind == "drawer":
                role = {"back": "drawer_box_end", "side": "drawer_box_side",
                        "bottom": "drawer_box_bottom"}.get(k, role)
            plane = m["plane"] or route["planes"].get(k, "xy")
            a, b = PLANES.get(plane, ("l", "b"))
            axes = dict(w=w, h=h, d=d)
            if k in {"shelf", "tray", "top", "bottom"} or supports:
                axes["w"] = sizes.get("w") or inside
            if k in FACES and not sizes.get("h"):
                openings = by_kind["opening"] + [members[r["target"]] for r in m["relations"]["cutout"]]
                axes["h"] -= max((c["sizes"].get("h", 0) for c in openings if "recess" in c["features"]), default=0)
            length = sizes.get("l") or axes.get(a, 0)
            breadth = sizes.get("b") or axes.get(b, 0)
            if m["form"] == "path":
                length = run_length(m, w, h, d)
            if k == "tray":
                length = sizes.get("l") or sizes.get("w") or max(0, inside - 26)
            if m.get("piece_widths") and not sizes.get("l") and a == "w":
                for width, count in Counter(m["piece_widths"]).items():
                    emit(role, width, breadth, total=count, shape=True)
            else:
                emit(role, length, breadth, shape=True)
            profile = sizes.get("profile", 0)
            if spatial and k in {"platform", "slab", "worktop"} and stock.material == "stone" and h > 40:
                profile = profile or h
            # A built stone profile and the actual slab gauge are separate.
            # A true solid slab already carries its full thickness in t.
            built = spatial and stock.material == "stone" and profile > 40
            if profile > t and (built or "monolithic" not in flags) and "top_only" not in flags:
                edges = {"front": length, "back": length, "left": breadth, "right": breadth}
                exposed = {e for e in edges if "exposed_" + e in flags}
                if not exposed and profile > 40 and stock.material == "stone":
                    exposed.add("front")
                for edge in sorted(exposed):
                    emit("stone_return" if stock.material == "stone" else "profile_return", edges[edge], profile)
                if "exposed_bottom" in flags:
                    emit("stone_underside" if stock.material == "stone" else "underside", length, breadth)

        for kind, count in allowance.items():
            if kind == "mount" and any("wall_hung" in c["features"] for c in children):
                continue
            if kind not in explicit and not (duplicate and kind == "mount"):
                fitting(kind, count)
        # A joint identifies a moving leaf. Its multiplicity is not a hardware quantity.
        if (k not in GROUPS | {"case", "hinge", "fixed_panel"} and
                (k == "door" or "hinged" in flags or m["relations"]["hinged_to"]) and
                not flags.intersection({"fixed", "sliding", "lift_up"}) and "hinge" not in explicit):
            fitting("hinge")
            cuts[-1]["leaf_height"] = h

        zones = by_kind["zone"]
        leaves = [c for c in children if c["kind"] in FACES]
        if k == "run":
            across = [c for c in children if c["kind"] not in FITTINGS and c["kind"] != "divider"]
        rows = children if k == "stack" else by_kind["drawer"]
        opening = split(across, "w", w)
        leaf = w if k == "stack" else split(leaves, "w", w)
        layout = face_layout(leaves, m, members, pack, w, h)
        rise = split(rows, "h", h)
        for c in children:
            ck = c["kind"]
            span = leaf if ck in FACES else w
            height = rise if k == "stack" or ck == "drawer" else h
            if c["ref"] in layout:
                span, height = layout[c["ref"]]
            if ck == "zone" and not across and k != "stack":
                height = h - sum(x["sizes"].get("h", 0)*amount(x) for x in zones if x is not c)
            clear = total_clear if ck in {"run", "stack"} else inside
            if c in across:
                span = c["sizes"].get("w") or opening
                clear = span*total_clear / w if w else span
            expand(c, (span, height, d), qty, block, ref, clear)

    for root in roots:
        expand(root, (0, 0, 0), 1)
    if not cuts and not shared:
        gaps.append(dict(element="", reason="No physical supply described"))
    return dict(blocks=blocks, cuts=cuts, links=links, counts=counts, gaps=gaps)
