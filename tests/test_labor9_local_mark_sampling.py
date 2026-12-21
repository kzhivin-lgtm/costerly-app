"""Equivalence on both axes, at image boundaries, and for level marks in either direction."""
import numpy as np
from use_cases.labor9 import local_marks as marks


def test_contiguous_row_sampling_equals_full_ring_test():
    ink = np.random.default_rng(42).random((64,89)) < .4
    for plane in (ink, ink.T):
        cache = {}
        for left,stop in ((0,plane.shape[1]),(7,43)):
            xs = np.arange(left,stop)
            for row in (0,5,32,len(plane)-1):
                ys = np.full_like(xs,row)
                for radius in range(3,13):
                    np.testing.assert_array_equal(marks._line_rings(plane,xs,ys,radius,cache),
                                                  marks.rings(plane,xs,ys,radius))


def test_both_edges_and_full_bar_required_for_level():
    ink = np.zeros((80,94),bool)
    h,half = 9,14
    y = np.arange(h)
    for sign in (-1,1):
        ink[11+y,49+sign*np.rint(half*y/h).astype(int)] = True
    ink[20,35:64] = True
    assert marks.triangle(ink,(31,20,67,34))
    assert marks.triangle(ink[::-1],(31,46,67,60))
    ink[20,35:45] = False
    assert not marks.triangle(ink,(31,20,67,34))
