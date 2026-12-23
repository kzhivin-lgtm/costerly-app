"""Stock resolution precedes all dependent cuts. Thickness belongs to a construction group."""
from collections import defaultdict
from dataclasses import dataclass, replace

from .members import FACES, FITTINGS

STONES = {"marble", "granite", "limestone", "quartzite", "travertine", "stone"}
DEFAULTS = dict(stone=20, engineered_stone=20, mdf=18, veneered_mdf=18, acrylic_one_sided=17,
                acrylic_two_sided=17, hpl_one_sided=17, glass=6, mirror=5, metal=2, solid_wood=20)
SCOPES = {"back": "back", "drawer_bottom": "back", "glass": "glazing", "shelf": "interior",
          "tray": "interior", "drawer_box": "interior", "drawer": "face", **dict.fromkeys(FACES, "face")}


@dataclass(frozen=True)
class Stock:
    material: str
    finish: str = ""
    thickness: float = 0
    basis: str = "fallback"
    species: str = ""
    base: str = ""
    surface: str = ""


def specification(row):
    name, base = row["material"], row["base"]
    if name == "veneer":
        name = "veneered_mdf"
    material = "stone" if name in STONES else name
    return Stock(material, row["finish"], max(0, row["thickness"]), row["origin"],
                 name if name in STONES else "", base)


class Stocks:
    def __init__(self, doc, roots):
        self.spatial = "interpretation" in doc
        self.palette = {s["key"]: specification(s) for s in doc["stocks"]
                        if s["material"] not in ("", "inherit", "unknown")}
        available = {s for s in self.palette.values() if s.material != "hardware"}
        self.body = self.palette.get("body") or (next(iter(available)) if len(available) == 1 else Stock("mdf"))
        self.known = defaultdict(list)

        def assign(m, parent, root):
            kind = m["kind"]
            if kind == "case":
                root = m["ref"]
            stock = self.palette.get(m["stock"]) or self.for_role(kind, parent)
            if kind in FITTINGS:
                stock = Stock("hardware", stock.finish if stock.material == "hardware" else "")
            stated = m["sizes"].get("t", stock.thickness)
            if self.spatial and kind == "back":
                # Inheriting a surface never imports the parent's core or gauge.
                stock = self.back(stock, parent)
                stated = m["sizes"].get("t") or stock.thickness
            if stock.material == "stone" and stated > 40 and "monolithic" not in m["features"]:
                m["sizes"].setdefault("profile", stated)
                stated = 0
            m["stock_value"] = replace(stock, thickness=stated)
            m["scope"] = root
            if stated:
                self.known[self.key(stock, kind)].append((root, stated))
            for child in m["children"]:
                assign(child, m["stock_value"], root)

        for m in roots:
            assign(m, self.body, m["ref"])

    def back(self, surface, parent):
        gauge = surface.thickness if surface == self.palette.get("back") else 0
        veneer = surface.material == "veneered_mdf"
        material = surface.material if surface.material in {"plywood", "ldsp"} and surface != parent else "mdf"
        return Stock(material, surface.finish if veneer or surface != parent else "", gauge or 6,
                     basis="specified" if gauge else "fallback", surface="veneer_one_sided" if veneer else "")

    def for_role(self, kind, parent):
        if self.spatial and kind == "back":
            return self.back(self.palette.get("back", parent), parent)
        if kind in FITTINGS:
            return Stock("hardware")
        if s := self.palette.get(SCOPES.get(kind)):
            if kind not in {"back", "drawer_bottom"} or s.thickness or s.basis == "specified":
                return s
        if kind in {"glass", "mirror"}:
            return Stock(kind)
        if kind in {"back", "drawer_bottom"}:
            visible = kind == "back" and parent.material == "veneered_mdf"
            return Stock("mdf", parent.finish if kind == "back" else "",
                         surface="veneer_one_sided" if visible else "")
        if parent.material == "hardware":
            parent = self.body
        return replace(parent, basis="inherited")

    @staticmethod
    def key(stock, kind):
        return (stock.material, stock.species, stock.base, stock.finish, stock.surface,
                kind in {"back", "drawer_bottom"})

    def resolve(self, member, kind=None):
        parent = member["stock_value"]
        s = self.for_role(kind, parent) if kind else parent
        role = kind or member["kind"]
        if s.thickness or s.material == "hardware":
            return s
        known = self.known[self.key(s, role)]
        local = {t for scope, t in known if scope == member["scope"]}
        choices = local or {t for _, t in known}
        if choices:
            thickness = max(choices)
        elif role in {"back", "drawer_bottom"} and s.material in {"mdf", "veneered_mdf", "plywood", "ldsp"}:
            thickness = 6
        else:
            thickness = DEFAULTS.get(s.material, 17)
        return replace(s, thickness=thickness)
