"""Select additive search cues and fallback planes for unsized components."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    cue: str
    planes: dict[str, str]
    suspended: bool = False


ROUTES = {
    "standard": Route("Search inside and outside for components, handles, opening hardware, "
                      "suspension, glass, lights, supports and material changes.",
                      dict(side="yz", divider="yz", shelf="xz", tray="xz", worktop="xz",
                           top="xz", bottom="xz", slab="xz")),
    "cabinet": Route("Separate face joints from supports. Trace continuous shelves.",
                     dict(filler="xy", end_panel="yz")),
    "wardrobe": Route("Compare open and closed views. Trace tiers, rails, trays, drawers and returns.",
                      dict(return_panel="yz", shoe_shelf="xz")),
    "kitchen": Route("Locate runs, appliance voids, shared tops, glazed leaves, lifts and lighting.",
                     dict(countertop="xz", backsplash="xy")),
    "dresser": Route("Locate drawer banks, divided fronts, internal boxes, feet and handles.",
                     dict(drawer_base="xz")),
    "sideboard": Route("Separate the overhanging top, glass leaves, frames and supports.", dict(cap="xz")),
    "vanity": Route("Locate the top, basin openings, shaped drawers and wall fixings.", dict(basin_top="xz")),
    "display_cabinet": Route("Distinguish glazing, reflections, trays, sliding leaves, tracks and lighting.",
                             dict(glass_side="yz", glass_shelf="xz")),
    "tv_unit": Route("Trace hanging bodies, platforms, returns, cable holes and loose decor.",
                     dict(platform="xz", end_panel="yz")),
    "shelving": Route("Trace shelf endpoints, continuous spans, uprights and angled ends.",
                      dict(upright="yz", panel="xz")),
    "hanging_shelf": Route("Locate independent shelves, brackets, concealed mounting and returns.",
                           dict(panel="xz", hanging_shelf="xz"), suspended=True),
    "door": Route("Locate each supplied leaf, frame, hinges, handle, transom and glazing.", dict(leaf="xy")),
    "door_cladding": Route("Identify applied skins and reveals. The existing door is a host.", dict(reveal="yz")),
    "wall_panels": Route("Trace separate planes, joints, reveals, slats and openings.", dict(reveal="yz")),
}


def select(product, members):
    names = ["standard"]
    for key in [product, *(m["kind"] for m in members if not m["parent"])]:
        if key in ROUTES and key not in names:
            names.append(key)
    routes = [ROUTES[n] for n in names]
    return dict(names=names, cues=[r.cue for r in routes],
                planes={k: v for r in routes for k, v in r.planes.items()},
                suspended=any(r.suspended for r in routes))
