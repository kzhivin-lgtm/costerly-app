"""Separate source annotation strokes from physical topology, independent of pen weight."""
from collections import defaultdict
from math import dist, hypot


def _graph(lines, tolerance):
    nodes, edges, adjacent = [], [], defaultdict(list)
    buckets = defaultdict(list)
    def node(point):
        key = tuple(int(v // tolerance) for v in point)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in buckets[(key[0] + dx, key[1] + dy)]:
                    if dist(nodes[i], point) <= tolerance:
                        return i
        i = len(nodes); nodes.append(point); buckets[key].append(i)
        return i
    for index, (a, b, width, color, path) in enumerate(lines):
        if color != (0., 0., 0.):
            continue
        u, v = node(a), node(b)
        if u == v:
            continue
        eid = len(edges); edges.append((u, v, index))
        adjacent[u].append((v, eid)); adjacent[v].append((u, eid))
    # Only original endpoint connections count here. A leader crossing a panel
    # must not make a structural junction before it has a semantic role.
    timer, entered, low, bridges = 0, {}, {}, set()
    for start in range(len(nodes)):
        if start in entered:
            continue
        entered[start] = low[start] = timer; timer += 1
        stack = [(start, -1, -1, iter(adjacent[start]))]
        while stack:
            u, parent, parent_edge, iterator = stack[-1]
            item = next(iterator, None)
            if item is None:
                stack.pop()
                if parent >= 0:
                    low[parent] = min(low[parent], low[u])
                    if low[u] > entered[parent]:
                        bridges.add(parent_edge)
                continue
            v, eid = item
            if eid == parent_edge:
                continue
            if v in entered:
                low[u] = min(low[u], entered[v])
            else:
                entered[v] = low[v] = timer; timer += 1
                stack.append((v, u, eid, iter(adjacent[v])))
    return nodes, edges, adjacent, bridges


def _distance_box(point, box):
    return hypot(max(box[0] - point[0], 0, point[0] - box[2]),
                 max(box[1] - point[1], 0, point[1] - box[3]))


def annotation_geometry(lines, *, text_regions=(), terminals=(), tolerance=.75):
    """Return confirmed leaders and exact excluded segment indices.

    Arrow terminals need a long shaft and two short, opposed open arms. Plain,
    dot and circle terminals additionally need an owned text anchor. Closed
    native boundary cycles are protected at every pen weight. Ambiguous strokes
    stay in physical geometry rather than being erased by a thickness cutoff.
    """
    nodes, edges, adjacent, bridges = _graph(lines, tolerance)
    used_heads, found = set(), []
    def length(eid):
        u, v, _ = edges[eid]
        return dist(nodes[u], nodes[v])
    def text_at(point):
        matches = [t for t in text_regions if _distance_box(point, t['bbox']) <= 12]
        return min(matches, key=lambda t: _distance_box(point, t['bbox']), default=None)
    def trace(tip, root, shaft, ignored):
        points, ids, prior, current = [nodes[tip], nodes[root]], [shaft], shaft, root
        seen = {shaft, *ignored}
        while text_at(nodes[current]) is None:
            options = [(v, e) for v, e in adjacent[current] if e not in seen and e in bridges]
            # A common callout root can fan out to other targets. It is not a
            # continuation of the current shaft, even without readable text.
            if len(options) != 1:
                break
            v, eid = options[0]
            if eid in used_heads or len(adjacent[current]) != 2:
                break
            seen.add(eid); ids.append(eid); points.append(nodes[v])
            prior, current = eid, v
        return points, ids
    for tip, neighbors in adjacent.items():
        if len(neighbors) != 3:
            continue
        for root, shaft in neighbors:
            if shaft not in bridges or length(shaft) < 25:
                continue
            wings = [(v, e) for v, e in neighbors if e != shaft]
            if any(e not in bridges or not 3 < length(e) < 25 for _, e in wings):
                continue
            a, b = [(nodes[v][0] - nodes[tip][0], nodes[v][1] - nodes[tip][1]) for v, _ in wings]
            s = (nodes[root][0] - nodes[tip][0], nodes[root][1] - nodes[tip][1])
            cross = lambda x, y: x[0]*y[1] - x[1]*y[0]
            dot = lambda x, y: x[0]*y[0] + x[1]*y[1]
            if (dot(s, a) <= 0 or dot(s, b) <= 0 or cross(s, a)*cross(s, b) >= 0
                    or max(length(e) for _, e in wings) * 2.5 > length(shaft)):
                continue
            arm_edges = [e for _, e in wings]
            points, chain = trace(tip, root, shaft, arm_edges)
            indices = [edges[e][2] for e in [*chain, *arm_edges]]
            found.append({'root': points[-1], 'tip': nodes[tip], 'polyline': list(reversed(points)),
                          'terminal_type': 'arrow', 'indices': indices,
                          'shaft_index': edges[shaft][2], 'head_indices': [edges[e][2] for e in arm_edges],
                          'caption': text_at(points[-1])})
            used_heads.update(arm_edges)
    excluded = {i for a in found for i in a['indices']}
    # A text-owned leader can also end without an arrow, or at a native circle.
    for root, neighbors in adjacent.items():
        caption = text_at(nodes[root])
        if caption is None:
            continue
        for tip, shaft in neighbors:
            if shaft not in bridges or edges[shaft][2] in excluded or length(shaft) < 25:
                continue
            points, chain = trace(root, tip, shaft, ())
            end = points[-1]
            if text_at(end) is not None:
                continue
            terminal = next((t for t in terminals if dist(end, t['center']) <= t['radius'] + tolerance), None)
            # Unmarked endpoints must be free; a physical boundary is not a leader.
            if terminal is None and len(adjacent[next(i for i, p in enumerate(nodes) if p == end)]) != 1:
                continue
            indices = [edges[e][2] for e in chain]
            found.append({'root': nodes[root], 'tip': end, 'polyline': points,
                          'terminal_type': terminal['kind'] if terminal else 'plain',
                          'indices': indices, 'shaft_index': edges[shaft][2], 'head_indices': [],
                          'caption': caption})
            excluded.update(indices)
    for item in found:
        item['source_path_ids'] = sorted({lines[i][4] for i in item['indices']})
        item['stroke_widths'] = sorted({lines[i][2] for i in item['indices']})
    return found, excluded
