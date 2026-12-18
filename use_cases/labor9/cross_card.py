"""Local projection matches between completed previews. No provider inputs or mutations."""
from collections import Counter, defaultdict
import re

from . import wall_ensemble as wall
from .general_resolution import screen_labels
from .lab import require


def capture(views, resolution, meta):
    """Reuse the verified PDF extraction. No images or PDF handles in the index."""
    frames, _ = screen_labels(views)
    spans = resolution.get("vector_evidence", {}).get("spans", {})
    surface = resolution.get("wall_set", {})
    entries = {}
    for view, frame in frames.items():
        crop = meta["crop_frames"][view]
        if not frame["quads"] and view not in surface.get("arrows", {}):
            continue
        entries[view] = dict(page=crop["page"], rotate=crop.get("rotate"),
                             labels=frame["labels"], quads=frame["quads"],
                             clip=frame["clip"])
    return dict(views=entries, spans=spans, arrows=surface.get("arrows", {}),
                local=surface.get("links", []), package=meta["package_sha256"],
                source=meta["source_sha256"], company=meta["company"], run=meta["run"],
                registry=meta["registry_sha256"], item=meta["object"],
                quantities=meta.get("source_quantities", []), mark=meta.get("mark"))


def bind(index, packet):
    """Join a verified projection index with its own final handoff only."""
    from .understanding_handoff import validate
    validate(packet)
    src = packet["source"]
    require(all(index[a] == src[b] for a, b in (
        ("source", "document"), ("package", "package"), ("run", "run"), ("item", "item")
    )), "stale projection index")
    require(all(v in packet["views"] and packet["views"][v]["page"] == f["page"]
                for v, f in index["views"].items()), "foreign projection")
    index["projections"] = {v: row["projection"] for v, row in packet["views"].items()
                            if row["content"] != "Context"}
    index["participants"] = []
    for eid, element in packet["elements"].items():
        if (element["scope"] not in ("make", "review") or element.get("possible_same_as")
                or element.get("existence") != "confirmed" or element.get("purpose") != "confirmed"):
            continue
        captions = (element.get("evidence") or {}).get("captions", [])
        for v in sorted({c["view"] for c in captions if c.get("placement") == "inside"}):
            refs = sorted({c["ref"] for c in captions if c["view"] == v and c.get("placement") == "inside"})
            index["participants"].append(dict(view=v, element=eid, role=element["role"], refs=refs))
    index["packet"] = packet["sha256"]
    return index


def _observations(frame):
    # Only independently anchored notes can participate. Unlabelled cells alone
    # are insufficient even when their edges match a dimension chain.
    groups = defaultdict(list)
    for ref, (_, text) in frame["labels"].items():
        role = wall.family(text)
        if re.match(r"^משטח(?:\s|$)", text):
            role = "worktop"
        if role:
            groups[role].append(ref)
    return groups


def _participants(row, view, refs):
    # Element IDs are local to their package. Never compare E1 with another E1.
    return sorted({c["element"] for c in row.get("participants", [])
                   if c["view"] == view and set(c["refs"]).intersection(refs)})


def _pairs(plan, face, p, v):
    a, b = plan["views"][p], face["views"][v]
    if p == v or (a["page"], a["rotate"]) != (b["page"], b["rotate"]):
        return
    marks = plan.get("mark"), face.get("mark")
    if all(marks) and marks[0] != marks[1]:
        return
    state = dict(roles={p: "plan_view", v: "elevation"},
                 wall_set=dict(arrows={p: plan["arrows"][p]},
                               observations={k: {v: refs} for k, refs in _observations(b).items()}),
                 vector_evidence=dict(spans=plan["spans"]), effective=dict(elements={}, features={}))
    frames = {p: a, v: b}
    for link in wall.pairings(state, frames, unique_edges=True):
        # A span by itself can match many elevations. Require multiple measured
        # intervals and a feature at each end before offering a cross-card link.
        if len(link["refs"]) < 2:
            continue
        state["wall_set"].pop("upper", None)
        state["effective"] = dict(elements={}, features={})
        if link["role"] == "worktop":
            wall.infer_upper(state, link, frames)
        upper = state["wall_set"].get("upper")
        # Plan references and elevation references must stay in their own scope.
        notes = link["notes"]
        refs = [r for r in upper["refs"] if r not in notes] if upper else []
        yield dict(plan_item=plan["item"], face_item=face["item"], plan=p, elevation=v,
                   mark=link["mark"]["letter"], refs=link["refs"], notes=link["notes"],
                   role=link["role"], edges=link["edges"],
                   intervals_mm=[plan["spans"][k]["mm"] for k in link["refs"]],
                   plan_elements=_participants(plan, p, notes),
                   face_elements=_participants(face, v, refs), upper=upper)


def match(entries):
    """Input is one immutable result per object in a single published run."""
    entries = list(entries)
    partitions = set()
    pages = defaultdict(list)
    roots = set()
    for row in entries:
        partitions.add(tuple(row[k] for k in ("company", "run", "source", "registry")))
        require(row["item"] not in roots, "duplicate object")
        roots.add(row["item"])
        for v, frame in row["views"].items():
            if v in row["arrows"] or not frame["quads"]:
                continue
            if row["projections"].get(v) in ("Front elevation", "Side view", "Rear view"):
                pages[frame["page"]].append((row, v))
    require(len(partitions) <= 1 and all(all(key) for key in partitions), "mixed evidence scope")
    links = []
    for row in entries:
        for p in row["arrows"]:
            if p not in row["views"] or row["projections"].get(p) != "Top view":
                continue
            for other, v in pages[row["views"][p]["page"]]:
                if row is other:
                    continue
                links.extend(_pairs(row, other, p, v))
    used = Counter()

    def claims(plan, face, p, v, mark, refs):
        return [(plan, "arrow", p, mark), (face, "elevation", v),
                *((plan, "interval", ref) for ref in set(refs))]

    for row in entries:
        for l in row["local"]:
            used.update(claims(row["item"], row["item"], l["plan"], l["elevation"],
                               l["mark"]["letter"], l["refs"]))
    resources = [claims(l["plan_item"], l["face_item"], l["plan"], l["elevation"],
                        l["mark"], l["refs"]) for l in links]
    for keys in resources:
        used.update(keys)
    for link, keys in zip(links, resources):
        conflict = any(used[key] > 1 for key in keys)
        link["status"] = "ambiguous" if conflict else "unique_projection"
    return sorted(links, key=lambda x: (x["plan_item"], x["plan"], x["face_item"], x["elevation"]))
