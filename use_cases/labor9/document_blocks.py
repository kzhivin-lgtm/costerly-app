"""Reconcile verified observations only in the current Detection's preview.

Original packets, routes and individual results stay immutable. The Blocks
view owns accepted quantities. Other observations carry references only.
"""
from collections import Counter
from copy import deepcopy
from itertools import pairwise

from . import cross_card, plan_sections, wall_ensemble as wall
from .casework_resolution import only, centre
from .lab import require, snapshot_digest
from .labor91 import blocks
from .labor91.projection import pixels
from .preview_session import generation


def _upper(link, left, right):
    """Both a plan anchor and a pair of otherwise unowned door fields are required."""
    upper = link["upper"]
    cabinet = only(link["plan_elements"])
    front = only(link["face_elements"])
    if not upper or not cabinet or not front:
        return
    plan = left["stages"]["blocks"]["assumed_scope"].get("scope."+cabinet, {})
    face = right["stages"]["blocks"]["assumed_scope"].get("scope."+front, {})
    if (plan.get("role"), face.get("role")) != ("cabinet", "fronts"):
        return
    if any(zone.get("status") != "owner_pending" for zone in (plan, face)):
        return
    fields = face["field_refs"]
    stage = right["stages"]
    f = stage["front"]
    v = link["elevation"]
    if len(fields) != upper["fronts"] or not set(fields) <= set(stage["blocks"]["unassigned_fields"]):
        return
    if any(f["fields"][i]["view"] != v or f["classification"][i]["role"] != "door" or
           f["classification"][i]["activation"] != upper["operation"] for i in fields):
        return
    box = pixels(f["frames"][v], upper["box"], "page_points")
    if not box or any(i not in f["placements"] for i in fields):
        return
    # Linked visible fields must not separate an interior from its parent.
    if any((set(rel.get("behind", [])) - set(fields) if fid in fields else
            set(rel.get("behind", [])).intersection(fields))
           for fid, rel in f.get("separation", {}).get("fields", {}).items()):
        return
    frame = f["frames"][v]
    seam = upper["division"] * frame["scale"] - frame["origin"][0]
    centers = sorted(centre(f["placements"][i]) for i in fields)
    if not (all(wall.inside(box, pt) for pt in centers) and centers[0][0] < seam < centers[1][0]):
        return
    width = left["index"]["spans"][upper["width_ref"]]["mm"]
    return dict(cabinet=cabinet, fronts=front, fields=sorted(fields), view=v, box=box, width_mm=width)


def _near_top(frame, quad, role):
    x, y, r, _ = quad
    return sorted(k for k, (b, text) in frame["labels"].items()
                  if x <= centre(b)[0] <= r and 0 <= y-centre(b)[1] <= 2*(b[3]-b[1])
                  and (wall.family(text) == role or
                       (role == "worktop" and text.startswith("משטח"))))


def _claim(row, view, kind):
    return only(x for x in row["participants"] if x["view"] == view
                and x["role"] and x["role"].split(".")[0] in kind)


def _base(link, left, right):
    """A perpendicular view must share a measured drawer interval, supporting
    labels and a common reference line. Equal nominal widths are insufficient.
    """
    p, f = left["index"], right["index"]
    v = link["elevation"]
    face = f["views"][v]
    axis = only(a["axis"] for a in p["arrows"][link["plan"]] if a["letter"] == link["mark"])
    if axis is None:
        return
    drawer = _claim(f, v, {"drawers"})
    if not drawer:
        return
    upper = link["upper"]["box"]
    for other in p["local"]:
        w = other["elevation"]
        if other["plan"] != link["plan"] or other["mark"]["axis"] == axis or w not in p["views"]:
            continue
        side = p["views"][w]
        if (side["page"], side["rotate"]) != (face["page"], face["rotate"]):
            continue
        side_claim = _claim(p, w, {"drawers"})
        if not side_claim:
            continue
        for mid, span in p["spans"].items():
            if span["view"] != w or span["axis"] != "y" or span["lo"] <= upper[3]:
                continue
            def aligned(q):
                return abs(q[1]-span["lo"]) < .5 and abs(q[3]-span["hi"]) < .5
            a = only(q for q in side["quads"] if aligned(q)
                     and any(wall.inside(q, centre(side["labels"][k][0])) for k in side_claim["refs"]))
            b = only(q for q in face["quads"] if aligned(q) and abs(q[0]-upper[0]) < 1
                     and abs(q[2]-upper[2]) < 1)
            if not a or not b:
                continue
            # Adjacent drawer notes can sit below the narrow drawer rectangle.
            if not any(b[0] <= centre(face["labels"][k][0])[0] <= b[2] and
                       b[1] <= centre(face["labels"][k][0])[1] <= b[3]+2*(b[3]-b[1])
                       for k in drawer["refs"]):
                continue
            if not any(abs(q[1]-upper[3]) < .5 and q[0] <= centre(a)[0] <= q[2]
                       and q[3] >= a[3] for q in side["quads"]):
                continue
            s, t = _near_top(side, a, "worktop"), _near_top(face, b, "worktop")
            if s and t:
                yield dict(side=w, front=v, side_element=side_claim["element"],
                           front_element=drawer["element"], height_ref=mid, height_mm=span["mm"],
                           top_refs=[s, t], box=a)


def _shelf_rows(base, left, right):
    """Measure vertical levels, not the number of shelves across hidden bays."""
    w, v = base["side"], base["front"]
    p, f = left["index"], right["index"]
    a = _claim(p, w, {"shelves", "shelving"})
    b = _claim(f, v, {"shelves", "shelving"})
    if not a or not b:
        return
    side = p["views"][w]
    levels = []
    for mid, span in p["spans"].items():
        if span["view"] != w or span["axis"] != "y" or span["hi"] >= base["box"][1]:
            continue
        for q in side["quads"]:
            if abs(q[1]-span["lo"]) > .5 or abs(q[3]-span["hi"]) > .5:
                continue
            if not (q[0] <= centre(base["box"])[0] <= q[2]):
                continue
            if set(a["refs"]).intersection(_near_top(side, q, "shelves")):
                levels.append((span["lo"], span["hi"], mid))
                break
    return a, b, sorted(levels)

def _shelves(link, base, left, right, media):
    import base64
    from io import BytesIO

    import numpy as np
    from PIL import Image

    witness = _shelf_rows(base, left, right)
    if not witness:
        return
    side, face, levels = witness
    if not levels or any(a[1] >= b[0] for a, b in pairwise(levels)):
        return
    v = base["front"]
    image = only(m for m in media if m["view"] == v)
    frame = right["stages"]["front"]["frames"][v]
    if not image or "origin" not in frame:
        return
    with Image.open(BytesIO(base64.b64decode(image["png"], validate=True))) as im:
        ink = 255 - np.asarray(im.convert("L"))
    def line(y, l, r):
        # Paired edges must be darker than their immediate surroundings.
        c = round(y*frame["scale"]-frame["origin"][1])
        if c < 3 or c+3 >= len(ink):
            return False
        stripe = ink[c-3:c+4, l:r].mean(axis=1)
        return max(stripe[2:5]) > 25 + np.median(stripe[[0, 1, 5, 6]])
    upper = link["upper"]["box"]
    plan = left["index"]
    plan_frame = plan["views"][link["plan"]]
    plan_shelf = _claim(plan, link["plan"], {"shelves", "shelving"})
    if not plan_shelf:
        return
    lanes = []
    for key, (x, end) in zip(link["refs"], pairwise(link["edges"])):
        if x < upper[2]-1 and end > upper[0]+1:
            continue
        span = plan["spans"][key]
        axis = "xy".index(span["axis"])
        if not any(span["lo"] <= centre(plan_frame["labels"][ref][0])[axis] <= span["hi"]
                   for ref in plan_shelf["refs"]):
            return
        l, r = [round(k*frame["scale"]-frame["origin"][0]) for k in (x, end)]
        if not 0 <= l < r <= ink.shape[1] or r-l < 12:
            return
        if not all(line(y, l+3, r-3) for lo, hi, _ in levels for y in (lo, hi)):
            return
        lanes.append([l, r])
    if lanes:
        return dict(side=side["element"], front=face["element"], plan=plan_shelf["element"], bays=lanes,
                    level_refs=[k for _, _, k in levels])


def _view(stages):
    return dict(stages=dict(stages, blocks=deepcopy(stages["blocks"])), assumptions=[])


def _link_feature(owner, other, kind, primary, witness, quantity, proof):
    # Only the owning feature contributes a quantity. References on the
    # perpendicular view do not generate a second production feature.
    a, b = owner["stages"]["blocks"], other["stages"]["blocks"]
    if primary not in a["feature_links"] or "scope."+witness not in b["assumed_scope"]:
        return
    feature = a["feature_links"][primary]
    if len(feature["block_refs"]) != 1 or feature.get("document_owner"):
        return
    target = feature["block_refs"][0]
    unit = dict(item=owner["item"], block=target, element=primary)
    feature.update(document_owner=unit, evidence=proof,
                   observation=dict(item=other["item"], element=witness))
    _refer(other, witness, unit)
    a["document"]["owned"][kind+"."+primary] = dict(owner=unit, quantity=quantity, evidence=proof)
    return unit


def _refer(view, eid, owner):
    block = view["stages"]["blocks"]
    key = "scope."+eid
    block["assumed_scope"].setdefault(key, dict(element=eid, block_refs=[])).update(
        status="linked", owner=owner, creates_unit=False, quantity=0)
    block["document"]["references"][eid] = owner
    block["pending"] = [p for p in block["pending"] if p.get("element") not in (eid, key)]
    unresolved = block["scope_coverage"]["unresolved_claims"]
    if eid in unresolved:
        unresolved.remove(eid)


def _surface(result, view, refs):
    """An untyped proposed surface may be tied to its own printed label."""
    packet = result["stages"]["packet"]
    frame = result["index"]["views"][view]
    def supports(element):
        if (element["scope"] != "review" or element.get("possible_same_as") or not element.get("proposal")
                or wall.family(element["proposal"]["kind"]) != "worktop"):
            return False
        return any(obs["unit"] == "relative_1000" and obs["view"] == view
                   and any(wall.inside(wall.extent(frame, obs["box"]), centre(frame["labels"][r][0]))
                           for r in refs)
                   for key in element["observations"] for obs in [packet["observations"][key]])
    return only(eid for eid, element in packet["elements"].items() if supports(element))


def _apply(link, unit, cards, views):
    a, b = link["plan_item"], link["face_item"]
    left, right = (cards[k]["result"] for k in (a, b))
    quantity = cards[b]["scope"]["quantity"]
    local = views[b]["stages"]
    bid = blocks.bind_registered_upper(local["blocks"], local["front"], unit)
    owner = dict(item=b, block=bid, element=unit["fronts"])
    _refer(views[a], unit["cabinet"], owner)
    _refer(views[b], unit["fronts"], owner)
    local["blocks"]["document"]["owned"][bid] = dict(owner=owner, quantity=quantity,
        width_mm=unit["width_mm"], field_refs=unit["fields"], anchor=dict(item=a, element=unit["cabinet"]))
    base = only(_base(link, left, right))
    if not base:
        return
    _link_feature(views[a], views[b], "drawer", base["side_element"], base["front_element"],
                  quantity, dict(height_ref=base["height_ref"], height_mm=base["height_mm"]))
    # Worktop is a separate surface, not another drawer or independent cabinet.
    top = _surface(right, base["front"], base["top_refs"][1])
    if top:
        key = "worktop."+base["height_ref"]
        primary = dict(item=a, view=base["side"], surface=key)
        views[a]["stages"]["blocks"]["document"]["owned"][key] = dict(
            owner=primary, quantity=quantity, labels=base["top_refs"][0],
            observation=dict(item=b, element=top, view=base["front"], labels=base["top_refs"][1]))
        _refer(views[b], top, primary)
    shelves = _shelves(link, base, left, right, cards[b]["pack"]["media"])
    if shelves:
        count = len(shelves["level_refs"])*len(shelves["bays"])
        owner = _link_feature(views[a], views[b], "shelves", shelves["side"], shelves["front"],
                              quantity*count, shelves)
        if owner:
            _refer(views[a], shelves["plan"], owner)


def reconcile(cards):
    """Derive the current document view from scratch, never from a prior merge."""
    if not cards or len(cards)==1 and "plan_marks" not in next(iter(cards.values())):
        return {}
    require(len({generation(c) for c in cards.values()}) == 1 and
            len({tuple(c["scope"][k] for k in ("company", "run", "user")) for c in cards.values()}) == 1,
            "mixed Detection revisions")
    indexes = []
    for key, card in cards.items():
        result = card["result"]
        index = result.get("index")
        if not index:
            continue
        packet = result["stages"]["packet"]
        require(key == card["scope"]["item"] == index["item"] and
                index["packet"] == packet["sha256"] and
                card["meta"]["package_sha256"] == index["package"] and
                card["scope"]["quantity"] == packet["product"]["quantity"], "stale card")
        indexes.append(index)
    links = cross_card.match(indexes)
    views = {}
    def selected(key):
        if key not in views:
            view = views[key] = _view(cards[key]["result"]["stages"])
            view["item"] = key
            out = view["stages"]["blocks"]
            out["document"] = dict(source=out.pop("sha256"), links=[], owned={}, references={})
        return views[key]

    for link in links:
        for key in (link["plan_item"], link["face_item"]):
            selected(key)["stages"]["blocks"]["document"]["links"].append(link)
    # A plan view already handled above has priority over detached text.
    for assembly in plan_sections.match(cards):
        if any(m["item"] in views for m in assembly["members"]):
            continue
        tops = [m for m in assembly["members"] if m["worktop"]]
        primary = tops[0] if tops else assembly["members"][0]
        owner = dict(item=primary["item"],block=primary["block"],element=primary["worktop"] or primary["root"])
        assembly["owner"] = owner
        for side in assembly["members"]:
            view = selected(side["item"])
            info = view["stages"]["blocks"]["document"]
            info["assembly"] = assembly
            if side==primary:
                info["owned"][assembly["id"]] = dict(owner=owner,quantity=assembly["quantity"])
            elif side["worktop"]:
                _refer(view,side["worktop"],owner)
    for key,card in cards.items():
        if key in views or "plan_marks" not in card:
            continue
        stages = card["result"]["stages"]
        for bid,block in stages["blocks"]["blocks"].items():
            runs = plan_sections.occupied_runs(stages["packet"],block,card["plan_marks"])
            if runs:
                selected(key)["stages"]["blocks"]["blocks"][bid]["occupied"] = runs
    # Even unique projection pairs may compete for a single physical claim.
    def claims(link):
        return [(link["plan_item"], e) for e in link["plan_elements"]] + [
                (link["face_item"], e) for e in link["face_elements"]]
    uses = Counter(claim for link in links for claim in claims(link))
    pending = {}
    for link in links:
        a, b = link["plan_item"], link["face_item"]
        qa, qb = (cards[k]["scope"]["quantity"] for k in (a, b))
        unit = _upper(link, cards[a]["result"], cards[b]["result"])
        if (link["status"] == "unique_projection" and unit and qa == qb
                and all(uses[c] == 1 for c in claims(link))):
            _apply(link, unit, cards, views)
        else:
            reason = "quantity_conflict" if qa != qb else ("ambiguous" if unit else "insufficient_evidence")
            # Competing elevations for one plan arrow are alternatives to the
            # same anchor. Never sum up pairwise ranges for that anchor.
            group = a, link["plan"], link["mark"]
            note = pending.setdefault(group, dict(basis=reason, plan=link["plan"], mark=link["mark"],
                                                   working="keep_separate", items=[], creates_unit=False))
            note["items"] = sorted(set(note["items"]) | {a, b})
            if len(note["items"]) > 2:
                note["basis"] = "ambiguous"
    for note in pending.values():
        values = [cards[key]["scope"]["quantity"] for key in note["items"]]
        note["quantity_range"] = [max(values), sum(values)]
        for key in note["items"]:
            views[key]["assumptions"].append(note)
    for view in views.values():
        out = view["stages"]["blocks"]
        doc = out["document"]
        doc["assumptions"] = view["assumptions"]
        out["sha256"] = snapshot_digest(out)
        counts = [f'{key.split(".")[0]} × {value["quantity"]}' for key, value in doc["owned"].items()]
        view["summary"] = " · ".join(["Linked views", *counts,
            f'{len(doc["references"])} references', f'{len(view["assumptions"])} unresolved links'])
    return views
