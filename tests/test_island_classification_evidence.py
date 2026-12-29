"""Adversarial controls for Classification evidence."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from agents.ocr_comparison import ACTIVE_COMPARISON
from agents.island_classification_evidence import corrections, resolve, raster_axes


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

    def test_agreement_still_allows_an_explicit_horizontal_cut(self):
        self.views["subject"]["t"] = "top_view"
        self.caption("section C-C")
        self.assertEqual(self.choose("top_view"), "section")

    def aligned_front(self):
        self.views["face"] = dict(t="front_elevation", core_bbox=[30, 180, 70, 245])
        self.spans["face"] = dict(x={37}, y={98})

    def test_plan_requires_a_measured_aligned_companion(self):
        self.caption("plan")
        self.assertEqual(self.choose("section"), "section")
        self.aligned_front()
        self.assertEqual(self.choose("section"), "top_view")
        self.spans["face"]["x"] = {45}
        self.assertEqual(self.choose("section"), "section")
        self.spans["face"]["x"] = {37}
        self.views["face"]["core_bbox"] = [190, 180, 230, 245]
        self.assertEqual(self.choose("section"), "section")

    def test_both_horizontal_projections_and_local_names(self):
        self.aligned_front()
        for caption, expected in (("план", "top_view"), ("תכנית", "top_view"),
                                  ("תוכנית", "top_view"), ("bottom view", "bottom_view")):
            self.views["subject"]["t"] = expected
            self.caption(caption)
            self.assertEqual(self.choose("section"), expected)

    def test_unlabelled_or_contradictory_cut_is_not_vetoed(self):
        self.aligned_front()
        for prior in ("front_elevation", "side_elevation", "top_view", "bottom_view"):
            self.views["subject"]["t"] = prior
            self.local.pop("margin_text", None)
            self.assertEqual(self.choose("section"), "section")
            for text in ("see plan", "section", "A-A", "разрез Б-Б", "חתך C-C"):
                self.caption(text)
                self.assertEqual(self.choose("section"), "section")
            self.caption("plan")
            self.local["margin_text"].append(["section A-A", [32, 2, 77, 14]])
            self.assertEqual(self.choose("section"), "section")

    def test_measured_elevation_requires_local_title(self):
        self.caption("elevation")
        self.assertEqual(self.choose("section"), "section")
        self.views["end"] = dict(t="side_elevation", core_bbox=[90, 30, 110, 140])
        self.assertEqual(self.choose("section"), "front_elevation")
        self.local["margin_text"] = [("elevation", [31, 92, 69, 103])]
        self.assertEqual(self.choose("section"), "section")
        self.caption("elevation")
        self.spans.clear()
        self.assertEqual(self.choose("section"), "section")

    def test_modifiers_do_not_promote_detail_or_reference(self):
        self.aligned_front()
        self.caption("top view")
        for mod in ("detail", "reference"):
            self.views["subject"]["mods"] = [mod]
            self.assertEqual(self.choose("section"), "section")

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


class ProjectionChecks(unittest.TestCase):
    def setUp(self):
        self.views = {
            "a": dict(p=1, t="top_view", core_bbox=[5, 200, 245, 244]),
            "b": dict(p=1, t="front_elevation", core_bbox=[4, 11, 250, 151]),
            "c": dict(p=1, t="side_elevation", core_bbox=[280, 9, 325, 154]),
        }
        self.spans = {
            "a": dict(x={1800}, y={330}),
            "b": dict(x={1800}, y={1100}),
            "c": dict(x={330}, y={1100}),
        }

    def changes(self, label="front_elevation", caption=""):
        rows = []
        for k, v in self.views.items():
            meta = dict(core_in_crop=[0, 0, 100, 100])
            if k == "a" and caption:
                meta["margin_text"] = [[caption, [20, 104, 80, 114]]]
            rows.append(dict(key=k, text=json.dumps(meta)))
        ctx = ACTIVE_COMPARISON.set(SimpleNamespace(vector_pages={1: {"strokes": b""}}))
        try:
            with patch("agents.island_classification_evidence.native_spans", return_value=self.spans):
                return corrections(self.views, {"a": label}, {1: {}, 2: {}}, [rows[:1], rows[1:]])
        finally:
            ACTIVE_COMPARISON.reset(ctx)

    def test_same_sheet_across_batches_two_independent_dimensions(self):
        self.assertEqual(self.changes(), [
            dict(id="a", before="front_elevation", after="top_view", why="shared_width_and_depth")
        ])
        self.assertEqual(self.changes("section")[0]["after"], "top_view")
        self.assertFalse(self.changes("section", "section K-K"))
        self.assertEqual(self.changes("front_elevation", "section K-K")[0]["after"], "section")
        self.assertEqual(self.changes("section", "plan")[0]["why"], "plan_title_and_aligned_width")

    def test_no_match_across_sheets_or_for_incomplete_geometry(self):
        self.views["c"]["p"] = 2
        self.assertFalse(self.changes())
        self.views["c"]["p"] = 1
        self.views["c"]["mods"] = ["detail"]
        self.assertFalse(self.changes())
        del self.views["c"]["mods"]
        self.spans["c"]["x"] = {325}
        self.assertFalse(self.changes())
        self.spans["c"]["x"] = self.spans["a"]["y"] = {1800}
        self.assertFalse(self.changes())


if __name__ == "__main__":
    unittest.main()
