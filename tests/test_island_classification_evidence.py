"""Adversarial controls for Classification evidence."""

import unittest
import numpy as np
from agents.island_classification_evidence import resolve, raster_axes


class Controls(unittest.TestCase):
    def setUp(self):
        self.key = "subject"
        self.views = {"subject": dict(t="front_elevation", core_bbox=[30, 30, 70, 140], mods=[])}
        self.local = {"core_in_crop": [30, 30, 70, 140]}
        self.spans = {"subject": dict(x={37}, y={75})}

    def choose(self, t):
        return resolve(self.key, self.views, t, self.local, self.spans)[0]

    def caption(self, label):
        self.local["margin_text"] = [(label, [46, 151, 77, 161])]

    def test_single_axis(self):
        self.spans["subject"]["y"].clear()
        self.assertEqual(self.choose("render"), "render")

    def test_no_dimension_or_ticks(self):
        gray = np.full((250, 160), 255, dtype=np.uint8)
        readings = [dict(text="330", box=[70, 151, 90, 163]), dict(text="840", box=[8, 81, 15, 99])]
        self.assertFalse(raster_axes(gray, [0, 0, 160, 250], [30, 30, 135, 140], readings))
        gray[169, 30:135] = 0
        gray[30:140, 18] = 0
        self.assertFalse(raster_axes(gray, [0, 0, 160, 250], [30, 30, 135, 140], readings))

    def test_photo_and_technical_drawing(self):
        for t in ("photograph", "technical_3d", "top_view", "unknown"):
            self.assertEqual(self.choose(t), t)

    def test_no_prior_projection(self):
        self.views["subject"]["t"] = "render"
        self.assertEqual(self.choose("render"), "render")

    def test_reference_and_detail(self):
        for mod in ("detail", "reference"):
            self.views["subject"]["mods"] = [mod]
            self.assertEqual(self.choose("render"), "render")

    def test_two_axes(self):
        self.assertEqual(self.choose("render"), "front_elevation")

    def test_annotation_alone(self):
        self.caption("B-B")
        self.assertEqual(self.choose("side_elevation"), "side_elevation")

    def test_interior_reference(self):
        self.local = dict(core_in_crop=[0, 0, 700, 700], margin_text=[["section B-B", [320, 311, 400, 322]]])
        self.assertEqual(self.choose("top_view"), "top_view")

    def test_inline_reference(self):
        self.caption("see section B-B at shelf")
        self.assertEqual(self.choose("front_elevation"), "front_elevation")

    def test_competing_caption(self):
        self.views["subject"]["t"] = "section"
        self.caption("A-A")
        self.local["margin_text"].append(["elevation", [142, 151, 220, 161]])
        self.assertEqual(self.choose("front_elevation"), "front_elevation")

    def test_no_measured_geometry(self):
        self.caption("section K-K")
        self.spans.clear()
        self.assertEqual(self.choose("front_elevation"), "front_elevation")

    def test_explicit_cut(self):
        for title in ("section A-A", "разрез Б-Б", "חתך C-C"):
            self.caption(title)
            self.assertEqual(self.choose("top_view"), "section")

    def test_disagreeing_prior_and_mark(self):
        self.views["subject"]["t"] = "section"
        self.caption("M-N")
        self.assertEqual(self.choose("top_view"), "top_view")

    def test_profile_without_companion(self):
        self.caption("side view")
        self.assertEqual(self.choose("section"), "section")

    def test_clear_side(self):
        self.views["face"] = dict(t="front_elevation", core_bbox=[170, 30, 400, 140])
        for title in ("מבט צד", "Вид сбоку", "side view"):
            self.caption(title)
            self.assertEqual(self.choose("section"), "side_elevation")

    def test_side_with_cut_caption(self):
        self.views["face"] = dict(t="front_elevation", core_bbox=[170, 30, 400, 140])
        self.caption("side view")
        self.local["margin_text"].append(["section D-D", [32, 2, 77, 14]])
        self.assertEqual(self.choose("section"), "section")

    def test_third_projection_must_agree(self):
        self.views["face"] = dict(t="front_elevation", core_bbox=[170, 30, 400, 140])
        self.views["plan"] = dict(t="top_view", core_bbox=[170, 170, 400, 230])
        self.spans["face"] = dict(x={120}, y={75})
        self.spans["plan"] = dict(x={120}, y={24})
        self.caption("elevation")
        self.assertEqual(self.choose("section"), "section")
        self.spans["plan"]["y"] = {37}
        self.assertEqual(self.choose("section"), "side_elevation")


if __name__ == "__main__":
    unittest.main()
