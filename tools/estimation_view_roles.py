"""Evidence for planning is separate from the projection used to measure a view."""
from collections import defaultdict
import re

CONTENT = ("Exterior", "Interior", "Construction detail", "Context", "Unknown")
CONTENT_PROMPT = """
Return one row in views per supplied view_id, exactly once. Use content to
classify what is shown separately
from the geometric projection. Exterior shows the outside/closed product,
Interior its internal arrangement, Construction detail a local assembly,
Context the surroundings, Unknown if ambiguous. An interior elevation can
still be Front elevation. Room plan means a room layout, not an opened cabinet.
Use the same view ids. Do not change object membership or count a repeated face.
"""

_INTERIOR = re.compile(r"\b(?:interior|internal) (?:layout|view|elevation)\b|внутренн\w* наполнен|חלוקה פנימית", re.I)
_CONTEXT = re.compile(r"\b(?:room|floor|apartment) plan\b|план (?:помещения|квартиры)|תכנית דירה", re.I)
_MOVING = {"drawer", "hinged_door", "lift_up", "pull_out_shelf", "unresolved_front"}


def linked_interior(source, main, inner, *, content=None, strict=False):
    """A role alone never establishes membership or a matching envelope."""
    pair = {main, inner}
    links = [r for r in source.get("accepted_observations", ())
             if {r.get("group_id_a"), r.get("group_id_b")} == pair
             and r.get("evidence_type") == "matching_topology"]
    if not links:
        return False
    kind = next((i.get("detection_view_kind") for i in source.get("islands", ())
                 if i["island_id"] == inner), None)
    texts = [r.get("observation") or "" for r in links]
    if kind in {"room_plan", "floor_plan"} or any(_CONTEXT.search(t) for t in texts):
        return False
    if not (kind == "interior_view" or any(_INTERIOR.search(t) for t in texts)
            or (not strict and content == "Interior")):
        return False
    return _matching_spans(source, pair, strict=strict)


def _matching_spans(source, pair, *, strict):
    for row in source.get("dimension_correspondences", ()):
        if {row.get("group_id_a"), row.get("group_id_b")} != pair:
            continue
        facts = [f for f in row.get("evidence_facts", ()) if f.get("evidence_type") == "dimension_equality"]
        if len(facts) < 2:
            continue
        if not strict:
            return True
        witnesses = {frozenset(f["source_fact_ids"]) for f in facts if f.get("source_fact_ids")}
        if len(witnesses) >= 2:
            return True
    return False


def _paired_elevation(source, front, plans):
    """Without a Detection hint, require an independently linked footprint."""
    if len(plans) != 1 or front in plans:
        return False
    pair = {front, *plans}
    kinds = {r.get("evidence_type") for r in source.get("accepted_observations", ())
             if {r.get("group_id_a"), r.get("group_id_b")} == pair}
    return ({"matching_topology", "unique_geometry"} <= kinds
            and _matching_spans(source, pair, strict=True))


def planning_views(views, island_map, front, detection):
    """Return a planning-only copy. No extra measurable axes or ownership are granted."""
    original = island_map["islands"]
    planning = dict(original)
    supplied = island_map.get("view_content")
    if not isinstance(supplied, dict):
        supplied = {}
    content = {v: supplied.get(v) if supplied.get(v) in CONTENT else "Unknown" for v in original}
    evidence = {}
    faces = defaultdict(list)
    for face in front:
        if face["role"] in _MOVING:
            faces[face["view_id"]].append(face)
    for obj in detection.get("objects", ()):
        own = {i["island_id"]: i.get("detection_view_kind") for i in obj.get("islands", ())
               if i["island_id"] in views and views[i["island_id"]]["object_id"] == obj["object_id"]}
        grounded = {}
        for v, kind in own.items():
            rows = faces.get(v, ())
            if not rows:
                continue
            if content[v] in {"Context", "Construction detail"}:
                island_map.setdefault("understanding_issues", {}).setdefault(obj["object_id"], []).append({
                    "view_id": v, "reason": "view_content_conflict", "content": content[v]})
            ids = {f.get("candidate_id") for f in rows}
            cells = {c["id"]: c for c in views[v].get("candidates", ())}
            if len(rows) != len(ids) or not ids <= cells.keys():
                continue
            roles = {f["role"] for f in rows}
            if roles == {"unresolved_front"}:
                continue
            grounded[v] = roles
            if content[v] == "Unknown":
                if kind == "interior_view":
                    content[v] = "Interior"
                elif kind == "front_elevation":
                    content[v] = "Exterior"
        # Recover a unique working elevation from independent detection and
        # grounded moving contours. Never promote a second depiction of it.
        primary = [v for v in grounded if original[v] == "Front elevation"]
        if not primary:
            plans = [v for v in own if original[v] == "Top view"]
            candidates = [v for v in grounded if content[v] == "Exterior" and len(faces[v]) >= 2
                          and not views[v].get("arrows")
                          and (own[v] == "front_elevation" or
                               (not own[v] and original[v] in {"Other", "Room plan"}
                                and _paired_elevation(obj, v, plans)))]
            if len(candidates) == 1:
                v, = candidates
                planning[v] = "Front elevation"
                evidence[v] = ("detection_front_and_grounded_faces" if own[v]
                               else "exterior_faces_and_linked_footprint")
                primary = [v]
        for v, roles in grounded.items():
            if "drawer" not in roles or not roles <= {"drawer", "unresolved_front"}:
                continue
            if content[v] in {"Context", "Construction detail"} and original[v] not in {"Front elevation", "Other"}:
                continue
            face_ids = {f["candidate_id"] for f in faces[v]}
            if any(c.get("source") != "raster_cell" for c in views[v]["candidates"]
                   if c["id"] in face_ids):
                continue
            parents = [p for p in primary if p != v and grounded[p] == {"hinged_door"}
                       and linked_interior(obj, p, v, content=content[v],
                                           strict=(original[v] not in {"Other", "Front elevation"} or
                                                   content[v] in {"Context", "Construction detail"}))]
            if len(parents) == 1:
                content[v] = "Interior"
                # Preserve the internal faces as observations, never a second
                # exterior block. The product planner still verifies its layout.
                if original[v] not in {"Other", "Front elevation"}:
                    planning[v] = "Other"
                    evidence[v] = "linked_interior_with_matching_spans"
        for v, kind in own.items():
            if content[v] == "Unknown":
                content[v] = {"interior_view": "Interior", "detail": "Construction detail",
                              "room_plan": "Context", "floor_plan": "Context"}.get(kind, "Unknown")
    island_map["view_content"] = content
    # A recovered elevation may be measured only after a separate native
    # calibration check. Never convert a plan/section or a render to an axis.
    island_map["elevation_candidates"] = sorted(
        v for v in evidence if original[v] == "Other" and planning[v] == "Front elevation")
    for v, reason in evidence.items():
        oid = views[v]["object_id"]
        island_map.setdefault("understanding_issues", {}).setdefault(oid, []).append({
            "view_id": v, "reason": "projection_conflict", "projection": original[v],
            "content": content[v], "planning_basis": reason})
    return planning
