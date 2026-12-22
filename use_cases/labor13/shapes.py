"""Planar measurements in mm. Drawing coordinates stay attached for presentation."""
from math import dist, pi, radians


def path_for(mark, frames):
    """A supplied outline or an existing crop path. A box only locates a mark."""
    nums = mark.get("points", ())
    if len(nums) >= 4 and len(nums) % 2 == 0:
        return [[x, y] for x, y in zip(nums[::2], nums[1::2])]
    return frames.get(mark.get("view"), {}).get(mark.get("contour"), [])


def run_length(member, w, h, d):
    sizes = member["sizes"]
    if sizes.get("developed") or sizes.get("l"):
        return sizes.get("developed") or sizes["l"]
    points = member["path"]
    if member["form"] != "path" or len(points) < 2:
        return w
    dx, dy = {"xz": (w, d), "yz": (d, h)}.get(member["plane"], (w, h))
    xs, ys = zip(*points)
    sx = dx / (max(xs) - min(xs)) if max(xs) > min(xs) else 0
    sy = dy / (max(ys) - min(ys)) if max(ys) > min(ys) else 0
    path = [(x*sx, y*sy) for x, y in points]
    return sum(dist(a, b) for a, b in zip(path, path[1:]))


def polygon(points, length, breadth):
    xs, ys = zip(*points)
    x0, y0 = min(xs), min(ys)
    dx, dy = max(xs) - x0, max(ys) - y0
    if not dx or not dy:
        return None
    path = [[(x - x0)*length / dx, (y - y0)*breadth / dy] for x, y in points]
    sides = list(zip(path, path[1:] + path[:1]))
    area = abs(sum(x*v - y*u for (x, y), (u, v) in sides)) / 2
    if area > 0:
        return area, sum(dist(a, b) for a, b in sides), path


def measure(form, sizes, length, breadth, points=()):
    """Keep net area, edge path and rectangular blank independent."""
    r = sizes.get("r") or sizes.get("dia", 0) / 2
    inner = sizes.get("ri", 0)
    if form in {"disk", "ring", "sector"} and r:
        length = breadth = 2*r
    if form == "arc":
        length = sizes.get("developed") or (r or inner) * radians(sizes.get("angle", 0)) or length
    if not length or not breadth or min(length, breadth) <= 0:
        return {}
    area, edge = length*breadth, 2*(length + breadth)
    extra = {}
    if form in {"disk", "ring", "sector"}:
        r = r or min(length, breadth) / 2
        angle = radians(sizes.get("angle", 360)) if form == "sector" else 2*pi
        if 0 <= inner < r and 0 < angle <= 2*pi:
            area = (r*r - inner*inner) * angle / 2
            edge = (r + inner)*angle + (2*(r - inner) if angle < 2*pi else 0)
            extra = dict(radius_mm=r, inner_mm=inner, radians=angle)
        else:
            extra["approximate"] = True
    elif form == "outline":
        result = polygon(points, length, breadth) if len(points) >= 3 else None
        if result:
            area, edge, extra["path_mm"] = result
        else:
            extra["approximate"] = True
    elif form == "arc" and not sizes.get("developed"):
        extra["approximate"] = True
    return dict(form=form, length_mm=length, width_mm=breadth, area_m2=round(area / 1e6, 9),
                edge_m=round(edge / 1000, 6), **extra)
