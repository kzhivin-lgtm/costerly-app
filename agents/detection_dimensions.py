"""Page-local PDF evidence. Only the working decisions enter the saved OCR package."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby, pairwise, product
from math import ceil, floor, prod
import re

import numpy as np

from agents.detection_page_fusion import center, rectangle, same, union, valid


@dataclass(frozen=True)
class Run:
    seq: int
    text: str
    box: tuple
    turn: int
    size: float
    ink: tuple | None

    @property
    def vertical(self):
        return self.turn % 180 == 90

    @property
    def pixels(self):
        return tuple(round(v) for v in self.box)


def orient(box, vertical):
    x, y, u, v = box
    return (y, x, v, u) if vertical else box


def overlap(a, b):
    return a[2] > b[0] and b[2] > a[0] and a[3] > b[1] and b[3] > a[1]


def _direction(row):
    angle = row.get("direction_degrees")
    if angle is None:
        return None
    near = round(angle / 90) * 90
    return near % 360 if abs(near - angle) < .5 else None


def _index_rails(lines, vertical):
    x, y, u, v = lines.T
    if vertical:
        x, y, u, v = y, x, v, u
    keep = (np.abs(y-v) < .2) & (np.abs(x-u) > 1)
    rails = np.column_stack((np.minimum(x,u), (y+v)/2, np.maximum(x,u)))[keep]
    mid = (rails[:, 0] + rails[:, 2]) * .5
    order = mid.argsort()
    return mid[order], rails[order]


def _scale(anchors):
    """Require three distinct values in a single dominant scale band."""
    if not anchors:
        return None
    ordered = sorted(anchors)
    ratios = [r for r, _ in ordered]
    best, support, tie = (), (0, 0), False
    for ratio in set(ratios):
        band = ordered[bisect_right(ratios, ratio*.982):bisect_left(ratios, ratio*1.018)]
        rank = len({value for _, value in band}), len(band)
        if rank > support:
            tie = rank[0] == support[0] and best and not set(band).intersection(best)
            support, best = rank, band
        elif rank[0] == support[0] and not set(band).intersection(best):
            tie = True
    if tie or support[0] < 3:
        return None
    return sum(r*v*v for r, v in best) / sum(v*v for _, v in best)


class DimensionPage:
    """One displayed page at 200 DPI. No document-specific state or global cache."""

    def __init__(self, data):
        self.runs = {n: Run(n, *r) for n, r in data["runs"].items()}
        self.ends = data["ends"]
        self.lines = np.frombuffer(data["strokes"], dtype=np.float32).reshape(-1, 4)
        self.rails = [_index_rails(self.lines, k) for k in (False, True)]
        x, y, u, v = self.lines.T
        dx, dy = np.abs(u-x), np.abs(v-y)
        length = np.maximum(dx, dy)
        mask = (length > 2) & (length < 30) & (np.minimum(dx, dy) > .6*length)
        self.ticks = defaultdict(list)
        for a, b, size in np.column_stack(((x+u)/2, (y+v)/2, length))[mask].tolist():
            self.ticks[int(a//8), int(b//8)].append((a, b, size))
        self.cells = defaultdict(list)
        for run in self.runs.values():
            a, b = center(run.box)
            self.cells[int(a//96), int(b//96)].append(run)
        self.scale = self.independent = None
        self._options = {}
        self.link = {}
        self.partitions = set()
        self.ordered = set()
        self.audit = dict(splits=[], vetoed=[], glyphs=0, codes=[], local_reused=0)
        self.native = []

    def nearby(self, box, margin=1):
        x, y, u, v = box
        for i in range(int(x//96)-1, int(u//96)+2):
            for j in range(int(y//96)-1, int(v//96)+2):
                for run in self.cells.get((i, j), ()):
                    cx, cy = center(run.box)
                    pad = margin * run.size
                    if x-pad <= cx <= u+pad and y-pad <= cy <= v+pad:
                        yield run

    def rails_at(self, vertical, low, high):
        xs, items = self.rails[vertical]
        return items[bisect_left(xs, low):bisect_right(xs, high)].tolist()

    def tick(self, vertical, x, y, h):
        if vertical:
            x, y = y, x
        return any(
            abs(a-x) < .85 and abs(b-y) < .85 and size < .75*h
            for i in range(floor((x-.85)/8), floor((x+.85)/8)+1)
            for j in range(floor((y-.85)/8), floor((y+.85)/8)+1)
            for a, b, size in self.ticks.get((i, j), ())
        )

    def calibrate(self, rows):
        anchors = []
        for row in rows:
            label = row["text"]
            box, direction = valid(row.get("bbox")), _direction(row)
            if not box or direction is None or not label.isdecimal() or len(label) > 4:
                continue
            value = int(label)
            if value < 5:
                continue
            vertical = direction % 180 == 90
            b = orient(box, vertical)
            x, y = center(b)
            h = b[3] - b[1]
            spans = self.rails_at(vertical, x-.35*h, x+.35*h)
            for l, t, r in set(map(tuple, spans)):
                if r-l >= 8 and abs(t-y) < 1.25*h:
                    anchors.append(((r-l)/value, value))
        return _scale(anchors)

    def native_runs(self, row):
        """Only exact digit sequences spanning the original writing axis."""
        text = row["text"].replace(" ", "")
        pos, turn = valid(row.get("bbox")), _direction(row)
        if not pos or turn is None or not text.isdecimal() or len(text) > 12:
            return []
        vertical = turn % 180 == 90
        l, t, r, b = orient(pos, vertical)
        items = []
        for run in self.nearby(pos, 1.5):
            if run.turn != turn:
                continue
            a, y, c, v = orient(run.box, vertical)
            if a >= l-1 and c <= r+1 and abs(y+v-t-b) < 2*(b-t):
                items.append(run)
        items.sort(key=lambda g: orient(g.box, vertical)[0], reverse=turn in (180, 270))
        choices = []
        for i in range(len(items)):
            value = ""
            for j in range(i, len(items)):
                value += items[j].text
                if not text.startswith(value):
                    break
                if value == text:
                    part = items[i:j+1]
                    box = orient(union([z.box for z in part]), vertical)
                    if abs(box[0]-l) <= 1 and abs(box[2]-r) <= 1:
                        choices.append(part)
                    break
        return choices[0] if len(choices) == 1 else []

    def bind(self, rows):
        self.scale = self.calibrate(rows)
        for row in rows:
            runs = self.native_runs(row)
            if not runs:
                continue
            self.native.append((row["reading_id"], runs))
            if len(runs) == 1 and runs[0].text == row["text"]:
                run = runs[0]
                self.link[row["reading_id"]] = run
                original = valid(row["bbox"])
                if original != run.pixels and min(run.pixels[2]-run.pixels[0], run.pixels[3]-run.pixels[1]) > 0:
                    row["span_bbox"] = row["bbox"]
                    row["bbox"] = rectangle(run.pixels)
                    self.audit["glyphs"] += 1

    def spans(self, run, scale=None):
        scale = self.scale if scale is None else scale
        if not scale or run.text.startswith("0") or len(run.text) > 6:
            return ()
        key = (run.seq, scale)
        if key in self._options:
            return self._options[key]
        x, y = center(orient(run.box, run.vertical))
        h = run.size
        result = set()
        for a, v, b in self.rails_at(run.vertical, x-.8*h, x+.8*h):
            if abs(y-v) > .86*h or abs(b-a-int(run.text)*scale) > .5*scale+.25+.003*(b-a):
                continue
            if self.tick(run.vertical, a, v, h) and self.tick(run.vertical, b, v, h):
                result.add((round(a, 2), round(v, 2), round(b, 2)))
        self._options[key] = tuple(sorted(result))
        return self._options[key]

    def continuous(self, vertical, left, right):
        if abs(left[1]-right[1]) > .45 or right[0] < left[2]-.45:
            return False
        if abs(right[0]-left[2]) <= .45:
            return True
        # A gap can contain another printed label spanning exactly that gap.
        x, y = (left[2]+right[0])/2, left[1]
        if vertical:
            x, y = y, x
        return any(
            abs(a-left[2]) < .45 and abs(v-left[1]) < .45 and abs(b-right[0]) < .45
            for run in self.nearby((x, y, x, y), 1.1) if run.vertical == vertical
            for a, v, b in self.spans(run)
        )

    def split(self, row):
        """Only a unique, physically marked partition can veto or split a reading."""
        text = row["text"].strip()
        if not self.scale or not re.fullmatch(r"[1-9]\d*(?: +\d+)*", text):
            return None
        digits, box = text.replace(" ", ""), valid(row.get("bbox"))
        if not box or not 2 <= len(digits) <= 12 or row.get("derived_line"):
            return None
        nearby = list(self.nearby(box))
        if len(nearby) < 2 or any(z.text == digits for z in nearby):
            return None
        solutions = {}
        for angle, runs in groupby(sorted(nearby, key=lambda z: z.turn), key=lambda z: z.turn):
            aligned = list(runs)
            vertical = angle % 180 == 90
            for parallel in (False, True):
                if parallel and (len(row.get("members", ())) != 2 or len(text.split()) != 2):
                    continue
                for base in aligned:
                    h = base.size
                    cy = center(orient(base.box, vertical))[1]
                    region = [z for z in aligned if .8 <= z.size/h <= 1.25 and
                              (parallel or abs(center(orient(z.box, vertical))[1]-cy) < .47*h)]
                    region.sort(key=lambda z: center(orient(z.box, vertical))[int(parallel)],
                                reverse=not parallel and angle in (180, 270))
                    for start in range(len(region)-1):
                        value = ""
                        for end in range(start, len(region)):
                            value += region[end].text
                            if not digits.startswith(value):
                                break
                            if value != digits:
                                continue
                            part = region[start:end+1]
                            if parallel and [z.text for z in part] != text.split():
                                continue
                            rect = union([z.box for z in part])
                            if (max(abs(i-j) for i,j in zip(rect,box)) > 1.35*h or
                                max(abs(i-j) for i,j in zip(center(rect),center(box))) > .95*h):
                                continue
                            ordered = sorted(part, key=lambda z: center(orient(z.box, vertical))[int(parallel)])
                            choices = [self.spans(z) for z in ordered]
                            if not all(choices) or prod(map(len, choices)) > 200:
                                continue
                            for path in product(*choices):
                                if parallel:
                                    if path[1][1]-path[0][1] <= h or abs(
                                        center(orient(part[0].box, vertical))[1] -
                                        center(orient(part[1].box, vertical))[1]) <= h:
                                        continue
                                elif not all(self.continuous(vertical,a,b) for a,b in pairwise(path)):
                                    continue
                                solutions[tuple(part), path] = tuple(zip(ordered,path))
                                if len(solutions) > 1:
                                    return None
        if solutions:
            (part, _), path = next(iter(solutions.items()))
            if not row.get("members"):
                self.partitions.add(path)
            return part

    def preserve_partitions(self, groups):
        result, anchors = [], []
        for group in groups:
            native = [r for r in group if r["lane"] == "native"]
            if len(native) == 1 and any(
                r["lane"] != "native" and r["key"] == native[0]["key"]
                and not r.get("members") and (r["lane"] != "rapid" or (r.get("confidence") or 0) >= .7)
                for r in group
            ):
                anchors.append(native[0])
            if len(native) < 2:
                result.append(group)
                continue
            indexed = defaultdict(list)
            for row in group:
                indexed[self.link.get(row["reading_id"])].append(row)
            paths = [path for path in self.partitions
                     if {g for g,_ in path} == indexed.keys() and len(set(t for _,t in path)) == len(path)]
            if len(paths) != 1 or any(sum(r["lane"] == "native" for r in rows) != 1 for rows in indexed.values()):
                result.append(group)
                continue
            for run, span in paths[0]:
                members = indexed[run]
                if len(members) == 1:
                    self.ordered.add(members[0]["reading_id"])
                result.append(members)
        self.independent = self.calibrate(anchors)
        return result

    def corroborate(self, row):
        run = self.link.get(row["reading_id"])
        if not run or not run.ink or row["lane"] != "native" or row["text"] != run.text:
            return None
        if row["reading_id"] in self.ordered:
            return "ordered_interval"
        if not self.independent or not run.turn or run.text in {"60","90"}:
            return None
        spans = self.spans(run)
        if len(spans) != 1 or spans != self.spans(run, self.independent):
            return None
        for z in self.nearby(run.box):
            if z == run:
                continue
            if same(z.pixels,run.pixels) or (z.ink and overlap(z.ink,run.ink)) or spans[0] in self.spans(z):
                return None
        return "native_interval"

    def trim(self, supporters, turn, box):
        """Trim only a side facing nearby ink. Round outward at the actual glyph."""
        runs = {self.link[r["reading_id"]] for r in supporters if r["reading_id"] in self.link}
        if len(runs) != 1 or not box or not any(r["lane"] == "native" for r in supporters):
            return box
        run, = runs
        if not run.ink or run.turn != turn or run.text != supporters[0]["text"]:
            return box
        x, y, u, v = run.ink
        bounds = (floor(x),floor(y),ceil(u),ceil(v))
        adjusted = list(box)
        for z in self.nearby(box):
            if z == run or not overlap(z.box, box):
                continue
            if not z.ink:
                return box
            if not overlap(box, z.ink):
                continue
            dx, dy = (b-a for a,b in zip(center(run.ink),center(z.ink)))
            sx, sy = abs(dx)/max(u-x,1), abs(dy)/max(v-y,1)
            if sx == sy:
                continue
            i = (2 if dx > 0 else 0) if sx > sy else (3 if dy > 0 else 1)
            adjusted[i] = (max(adjusted[i],min(bounds[i],ceil(z.ink[i+2]))) if i < 2
                           else min(adjusted[i],max(bounds[i],floor(z.ink[i-2]))))
        if adjusted[0] >= adjusted[2] or adjusted[1] >= adjusted[3]:
            return box
        if tuple(adjusted) != box:
            self.audit["trimmed"] = self.audit.get("trimmed", 0) + 1
        return tuple(adjusted)

    def codes(self, google, others, rapid, known):
        """Confirm an entire code at this position. Never use a bare prefix as a vote."""
        from agents.detection_observations import text_key

        words = {r["reading_id"]:r for r in google}
        code = re.compile(r"([^\W\d_]+)-(\d+)")
        peers = [(m.groups(), valid(r.get("bbox"))) for r in others
                 if (m := code.fullmatch(text_key(r["text"]))) and valid(r.get("bbox"))]
        candidates = []
        for line in google:
            refs = line.get("word_refs")
            if not refs or line["reading_id"] in known or not all(ref in words for ref in refs):
                continue
            pieces = [words[ref] for i,ref in enumerate(refs)
                      if not (i in (0,len(refs)-1) and words[ref]["text"].strip() in ("|","│"))]
            if len(pieces) not in (2,3) or not all(valid(r.get("bbox")) for r in pieces):
                continue
            prefix, suffix = pieces[0]["text"], pieces[-1]["text"]
            if not re.fullmatch(r"[^\W\d_]+", prefix) or not suffix.isdecimal():
                continue
            if len(pieces) == 3 and pieces[1]["text"] not in ("-", "‐", "‑"):
                continue
            left, right = valid(pieces[0]["bbox"]), valid(pieces[-1]["bbox"])
            box = union([left, right])
            l, t, u, b = box
            h = b-t
            if not -.1*h <= right[0]-left[2] <= 1.2*h or abs(center(left)[1]-center(right)[1]) > .3*h:
                continue
            # Both optical readings have to describe the same physical tag.
            matches = [(value, pos) for value, pos in peers if same(box,pos)
                       and min(u,pos[2])-max(l,pos[0]) >= .5*(u-l)
                       and min(b,pos[3])-max(t,pos[1]) >= .5*h]
            if {v for v,pos in matches} != {(text_key(prefix),suffix)}:
                continue
            if any((r.get("confidence") or 0) >= .7 and (pos := valid(r.get("bbox")))
                   and l <= center(pos)[0] <= u and t <= center(pos)[1] <= b for r in rapid):
                continue
            dashes = {(round(x,1),round(y,1),round(z,1)) for x,y,z in
                      self.rails_at(False, left[2]-.15*h, right[0]+.15*h)
                      if .2*h <= z-x <= .9*h and abs(y-(t+b)/2) < .23*h
                      and x >= left[2]-.16*h and z <= right[0]+.16*h}
            if len(dashes) != 1:
                continue
            members = [r["reading_id"] for r in pieces]
            candidates.append((dict(line,text=prefix+"-"+suffix, bbox=rectangle(box),
                                    word_refs=members, members=members),set(matches)))
        for row, matches in candidates:
            if any(row is not other and matches & links for other,links in candidates):
                continue
            self.audit["codes"].append(row["reading_id"])
            yield row

    def expand(self, rows, original, split):
        """Allocate page-local child references. Do not reassemble split rows."""
        expanded = []
        for row in rows:
            ref = row["reading_id"]
            part = self.split(row)
            if not part:
                expanded.append(row)
                continue
            children = []
            for j, run in enumerate(part):
                key = f"{ref}.{j}"
                child = dict(row, reading_id=key, text=run.text, bbox=rectangle(run.pixels),
                             parent_reading_id=ref)
                self.link[key] = run
                original[key] = {k:v for k,v in child.items() if k != "lane"}
                expanded.append(child)
                children.append(key)
            split[ref] = children
            self.audit["splits"].append(dict(source=original[ref], children=children,
                                            pdf_runs=[z.seq for z in part]))
        return expanded
