"""Join observations once, preserving the supplied axes and the selected source."""
from collections import defaultdict

from .shapes import path_for

FITTINGS = {
    "hinge": "hinge", "slide": "drawer_slide", "handle": "handle", "mount": "mounting_kit",
    "gas_lift": "gas_lift", "light": "light_fixture", "rail": "wardrobe_rail", "leg": "support_leg",
    "track": "sliding_track", "hook": "coat_hook", "push_latch": "push_latch", "fitting": "hardware",
    "hardware": "hardware", "led_strip": "led_strip_run", "profile": "led_profile_kit", "driver": "led_driver",
}
FACES = {"door", "fixed_panel", "drawer_front"}
SHELL = {"side", "top", "bottom", "back", "divider", "mount"}


def common_bodies(packs, descriptions):
    """Only explicit cross-card observations can describe one common structure."""
    shared = defaultdict(dict)
    for oid, doc in descriptions.items():
        for claim in doc["shared"]:
            cards = {oid, *claim["cards"]}
            if len(cards) < 2 or not cards <= descriptions.keys():
                continue
            roots = {}
            for other in cards:
                choices = [m for m in descriptions[other]["members"] if m["kind"] == "case" and not m["parent"]]
                if len(choices) == 1:
                    roots[other] = choices[0]
            if set(roots) != cards or roots[oid]["ref"] != claim["ref"]:
                continue
            if len({packs[k]["card"]["quantity"]*(m["qty"] or 1) for k, m in roots.items()}) != 1:
                continue
            owner = min(cards)
            explicit = {}
            for key in sorted(cards):
                for m in descriptions[key]["members"]:
                    if m["parent"] == roots[key]["ref"] and m["kind"] in SHELL:
                        explicit.setdefault(m["kind"], key)
            for key, root in roots.items():
                shared[key][root["ref"]] = dict(owner=owner, explicit=explicit,
                    suspended=any("wall_hung" in m["features"] for m in roots.values()))
    return shared


def collect(doc, observations, pack, gaps):
    members = {}
    readings = {r[0]: r[3] for r in pack["evidence"]["readings"]}
    paths = {m["view"]: (m.get("front") or {}).get("outlines", {}) for m in pack["media"]}

    def add(m):
        ref = m["ref"]
        if not ref or ref in members:
            ref = f"member-{len(members)+1}"
            while ref in members:
                ref += "x"
        members[ref] = dict(m, ref=ref, features=set(m["features"]), sizes={}, refs=[], marks=[],
                            relations=defaultdict(list), children=[], path=[])
        return members[ref]

    for member in doc["members"]:
        add(member)
    for row in doc["sizes"]:
        m = members.get(row["ref"])
        value = row["mm"] or readings.get(row["reading"])
        if m and value and value > 0:
            m["sizes"][row["axis"]] = value
            if row["reading"]:
                m["refs"].append(pack["mapping"].get(row["reading"], row["reading"]))
    for link in doc["links"]:
        if link["ref"] in members and link["target"] in members:
            a, b = link["ref"], link["target"]
            if link["relation"] == "cutout" and members[a]["kind"] == "opening":
                a, b = b, a
            members[a]["relations"][link["relation"]].append(dict(link, ref=a, target=b))
            if (link["relation"] in {"left_support", "right_support"} and a != b
                    and members[a]["kind"] == members[b]["kind"] == "case"):
                members[a].setdefault("adjacent", set()).add(b)
                members[b].setdefault("adjacent", set()).add(a)
    locations = list(doc["appearances"])
    for obs in observations:
        ref, role = obs["ref"], obs["role"]
        m = members.get(ref)
        if m is None:
            m = add(dict(ref=ref, kind=role, parent=obs["parent"], qty=obs["qty"], stock="inherit",
                         plane="", form="rect", features=[]))
        elif m["kind"] in {"panel", "other"} and role not in FITTINGS:
            m["kind"] = role
        if obs["qty"] and not m["qty"]:
            m["qty"] = obs["qty"]
        # Front records positive observations. Only Understanding can omit a case panel.
        m["features"].update(f for f in obs["features"] if f not in {"no_back", "no_bottom"})
        if obs["motion"] and not m["features"].intersection({"sliding", "fixed", "lift_up", "hinged", "push"}):
            m["features"].add(obs["motion"])
        locations.append(dict(obs, ref=m["ref"]))
    for a in locations:
        if m := members.get(a["ref"]):
            m["marks"].append(a)
            if not m["path"]:
                m["path"] = path_for(a, paths)
                m["path_view"] = a["view"]
            if a["view"]:
                m["refs"].append(a["view"])
    roots = []
    for ref, m in members.items():
        seen, parent = {ref}, m["parent"]
        case = None
        while parent and parent in members and parent not in seen:
            seen.add(parent)
            if case is None and members[parent]["kind"] == "case":
                case = members[parent]
            parent = members[parent]["parent"]
        if parent:
            if parent in seen or m["parent"] not in members:
                gaps.append(dict(element=ref, reason="Unresolved parent, retained locally"))
                m["parent"] = ""
        if case is not None:
            if m["kind"] == "door" and "fixed" not in m["features"]:
                case["features"].discard("no_back")
            if m["kind"] == "back" and m["parent"] and members[m["parent"]]["kind"] in {"zone", "stack"}:
                # A measured partial back replaces the default. An opening just reveals it.
                if m["sizes"].keys() & {"w", "h", "l", "b"}:
                    case["partial_back"] = True
                else:
                    m["shared_back"] = True
            if m["kind"] == "zone" and "wall_hung" in m["features"]:
                # A compartment shares the suspension of its shell.
                m["features"].discard("wall_hung")
                case["features"].add("wall_hung")
        target = members[m["parent"]]["children"] if m["parent"] else roots
        target.append(m)
    return members, roots
