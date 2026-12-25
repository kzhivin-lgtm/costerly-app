"""Geometry shared by the evidence and naming stages."""


def overlap(left, right):
    x, y, r, b = left
    u, v, s, t = right
    return max(0, min(r, s) - max(x, u)) * max(0, min(b, t) - max(y, v))


def area(box):
    return (box[2] - box[0]) * (box[3] - box[1])
