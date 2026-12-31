"""Distinct aligned inserts on the submitted crop and a unique technical view."""

import re
from functools import lru_cache
from itertools import combinations, pairwise

import cv2
import numpy as np


def polys(g):
    h, w = g.shape

    def detect(img):
        for c in cv2.findContours(img, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
            area = cv2.contourArea(c)
            if area < 0.00045 * w * h or area > 0.16 * w * h:
                continue
            length = cv2.arcLength(c, True)
            a = cv2.approxPolyDP(c, 0.032 * length, True)
            if len(a) != 3:
                continue
            pts = a[:, 0, :]
            s = sorted(np.linalg.norm(pts - np.roll(pts, 1, axis=0), axis=1))
            if (
                s[0] < s[1] * 0.55
                or abs(s[2] ** 2 - s[0] ** 2 - s[1] ** 2) > 0.24 * s[2] ** 2
            ):
                continue
            if abs(area / cv2.contourArea(a) - 1) > 0.25:
                continue
            yield np.array(cv2.boundingRect(c))

    found = []
    for img in [
        cv2.Canny(g, 50, 125),
        *[(g >= v).astype("uint8") for v in range(24, 256, 24)],
    ]:
        for b in detect(img):
            if not any(abs(b - t).max() < max(b[2:]) * 0.2 for t in found):
                found.append(b)
    return found


def repeated(boxes):
    # At least three separately located regions with a common cell boundary.
    # Accept either axis and either edge. Ignore nested copies of a contour.
    if len(boxes) > 60:
        return ()
    for raw in combinations(boxes, 3):
        b = np.stack(raw)
        size = b[:, 2:]
        # Compare aspect per region. Perspective changes absolute sizes along a row.
        if (size.min(axis=1) < 0.7 * size.max(axis=1)).any():
            continue
        for i in (0, 1):
            aligned = b[:, i]
            t = 1 - i
            positions = sorted(zip(b[:, t], b[:, t] + size[:, t], strict=True))
            if any(x[1] >= y[0] for x, y in pairwise(positions)):
                continue
            if min(np.ptp(aligned), np.ptp(aligned + size[:, i])) <= 0.20 * min(
                size[:, i]
            ):
                return tuple(tuple(map(int, x)) for x in raw)
    return ()


def make_probe(images):
    @lru_cache(None)
    def evidence(u):
        if u not in images:
            return ()
        img = images.gray(u)
        if img is None:
            return ()
        return repeated(polys(img))

    def probe(s, anchor, here, owner, facts, tech):
        # Look for an independently described shape in the original
        # source observation, not in a copied destination assertion.
        cues = []
        for task, fact in facts:
            if "source_id" in fact:
                continue
            text = fact["observation"].lower()
            if task != s:
                mention = re.search(r"(?<![\w-])" + re.escape(s) + r"(?![\w-])", text)
                if not mention:
                    continue
                text = text[mention.end() :].split("sheet-", 1)[0].split(";")[0]
            if not re.search(r"\b(?:no|not|without|absent)\b", text) and re.search(
                r"\btriang(?:le[s]?|ular)\b", text
            ):
                cues.append(task)
        if not cues or not evidence(s) or not evidence(anchor):
            return
        candidates = {u for u in here & tech if u != s and evidence(u)}
        if not candidates or not candidates <= owner[anchor]:
            return
        return [
            *sorted(set(cues)),
            s + " " + str(evidence(s)),
            anchor + " " + str(evidence(anchor)),
        ]

    return probe
