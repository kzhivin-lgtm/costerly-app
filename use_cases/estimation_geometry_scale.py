"""Corroborated physical pixel scale for an orthographic source view."""
from math import ceil
from statistics import median


def corroborated_scale(view, printed):
    anchors = {}
    for row in printed.get(view["view_id"], ()):
        size = view["width" if row["axis"] == "x" else "height"]
        span = (row["bounds"][1]-row["bounds"][0])*size/1000
        if span <= 0 or row.get("value_mm", 0) <= 0:
            continue
        key = (row["axis"], tuple(row["bounds"]), row["value_mm"])
        anchors.setdefault(key, (row["value_mm"]/span, span, row))
    rows = list(anchors.values())
    if not rows:
        return None
    clusters = [[r for r in rows if abs(r[0]/seed[0]-1) < .045] for seed in rows]
    clusters.sort(key=lambda rs: (len(rs), sum(r[1] for r in rs)), reverse=True)
    best = clusters[0]
    if len(best) < ceil(.7*len(rows)):
        return None
    # A split into equally supported conflicting scales is not a calibration.
    if any(len(other) == len(best) and not set(id(r) for r in other) & set(id(r) for r in best) for other in clusters[1:]):
        return None
    scale, _, source = max(best, key=lambda r: r[1])
    return scale, source
