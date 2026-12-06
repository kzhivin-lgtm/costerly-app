"""Recover uniquely dimensioned top footprints from owned native drawing views."""
from collections import Counter, defaultdict
from itertools import combinations, groupby
from statistics import median

from use_cases.estimation_geometry_scale import corroborated_scale


def _size_matches(measured, expected):
    return all(abs(actual - wanted) <= max(12, .08 * wanted)
               for actual, wanted in zip(sorted(measured), sorted(expected), strict=True))


def _periodic_tracks(segments):
    tracks = []
    for y, group in groupby(sorted(segments), key=lambda row: row[0]):
        strokes = sorted(set((a, b) for _, a, b in group))
        if len(strokes) < 4:
            continue
        lengths = [b - a for a, b in strokes]
        typical = median(lengths)
        if typical < 3:
            continue
        # Long coincident solid edges and small annotation ticks may share
        # the scanline. They are not individual strokes of the hidden edge.
        strokes = [(a, b) for a, b in strokes if .45 * typical <= b - a <= 1.4 * typical]
        chain = []
        for stroke in strokes:
            if chain and not .2 * typical <= stroke[0] - chain[-1][1] <= 1.05 * typical:
                if len(chain) >= 4:
                    tracks.append((y, chain[0][0], chain[-1][1]))
                chain = []
            chain.append(stroke)
        if len(chain) >= 4:
            tracks.append((y, chain[0][0], chain[-1][1]))
    return tracks


def _hidden_shelf_footprints(segments, scale, expected):
    # Either orientation is valid. A rounded hidden corner may shorten one
    # dashed track. One witnessed end must join both tracks at the same axis.
    for horizontal in (True, False):
        tracks, ends = [], []
        for a, b, _, color, _ in segments:
            if color != (0., 0., 0.):
                continue
            x1, y1 = a if horizontal else a[::-1]
            x2, y2 = b if horizontal else b[::-1]
            if abs(y1 - y2) <= .25 and abs(x1 - x2) >= 3:
                tracks.append((round((y1 + y2) / 2, 1), min(x1, x2), max(x1, x2)))
            if abs(x1 - x2) <= .7 and abs(y1 - y2) >= 4:
                ends.append(((x1 + x2) / 2, min(y1, y2), max(y1, y2)))
        for (top, a, b), (bottom, c, d) in combinations(_periodic_tracks(tracks), 2):
            left, right = min(a, c), max(b, d)
            width, depth = right - left, bottom - top
            if width <= 0 or depth <= 0 or not _size_matches((width * scale, depth * scale), expected):
                continue
            if min(b - a, d - c) < .8 * width:
                continue
            common_end = left if abs(a - c) <= 2 else right if abs(b - d) <= 2 else None
            if common_end is None:
                continue
            supported = [(y0, y1) for x, y0, y1 in ends if abs(x - common_end) <= 2]
            if not (any(abs(y0 - top) <= 2 and y1 > top + depth / 4 for y0, y1 in supported)
                    and any(abs(y1 - bottom) <= 2 and y0 < bottom - depth / 4 for y0, y1 in supported)):
                continue
            rectangle = [(left, top), (right, top), (right, bottom), (left, bottom)]
            yield rectangle if horizontal else [(y, x) for x, y in rectangle]


def recover_contours(source, views, anchors, targets):
    """Return a candidate only when both the target and source are unambiguous."""
    from tools.estimation_native_islands import extraction

    scaled_views = {}
    for vid, view in views.items():
        if calibration := corroborated_scale(view, anchors):
            scaled_views[vid] = calibration[0]
    native_segments = {}
    matches = defaultdict(list)
    for key, is_shelf, dimensions in targets:
        expected = tuple((dimensions.get(name) or {}).get("mm") for name in ("length", "width"))
        if not all(expected):
            continue
        for vid, scale in scaled_views.items():
            view = views[vid]
            for candidate in view.get("candidates", ()):
                left, top, right, bottom = candidate["bbox"]
                if candidate.get("polygon") and _size_matches(((right - left) * scale, (bottom - top) * scale), expected):
                    matches[key].append((vid, candidate["id"], candidate["polygon"]))
            if is_shelf:
                if vid not in native_segments:
                    page = source[view["page"] - 1]
                    _, native_segments[vid] = extraction(page, page.get_drawings(), view["bbox_normalized"])
                for polygon in _hidden_shelf_footprints(native_segments[vid], scale, expected):
                    identity = tuple(tuple(round(value, 1) for value in p) for p in polygon)
                    matches[key].append((vid, identity, polygon))
    occurrences = Counter((vid, ident) for choices in matches.values() for vid, ident, _ in choices)
    return {key: (choices[0][0], choices[0][2], isinstance(choices[0][1], tuple)) for key, choices in matches.items()
            if len(choices) == 1 and occurrences[choices[0][:2]] == 1}
