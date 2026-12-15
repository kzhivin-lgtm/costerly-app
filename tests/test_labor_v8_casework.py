"""Regression checks for Labor V8. No provider or project data required."""
import cv2
import numpy as np
import pytest

from tools.estimation_block_geometry import validated_view_spans
from tools.estimation_v9_source_review import FRONT_ROLES
from use_cases.cycle_facts.raster_dimensions import raster_spans
from use_cases.estimation_casework_notes import (
    add_casework_fittings, door_tiers, envelope_notes, niche_dimensions, rail_count,
)
from use_cases.manufacturing_lexicon import lookup, relevant_context


def note(text, *roles, kind="dimension", value="", ref="ocr"):
    return dict(quote=text, source_ref=ref, roles=list(roles), polarity="required", kind=kind, value=value)


@pytest.mark.parametrize("text", [
    "Ш260хВ270хГ60 см", "D600 x W2600 × H2700 mm", "width 260 × height 270 × depth 60 cm",
    'גובה 270 × רוחב 260 × עומק 60 ס"מ', "ширина 260 × высота 270 × глубина 60 см",
])
def test_localized_axes_are_explicit_and_share_the_unit(text):
    bound = envelope_notes([note(text, "carcass_side")])
    assert {k: v["mm"] for k, v in bound.items()} == dict(width=2600, height=2700, depth=600)
    assert all(v["refs"] == ["ocr"] and v["source_quote"] == text for v in bound.values())


def test_no_unowned_ambiguous_or_conflicting_dimension_triples():
    for text in ("270х260х60 см", "W2 x H3 x W4 cm", "W20 x H30 x D40", "W0 x H3 x D4 cm"):
        assert not envelope_notes([note(text, "carcass_side")])
    assert not envelope_notes([note("W20 x H30 x D40 cm", "drawer_front")])
    assert not envelope_notes([note(f"W{w} x H30 x D40 cm", "carcass_side") for w in [20, 21]])


def test_detection_lookup_excludes_calculation_only_vocabulary():
    text = "ширина глубина высота wardrobe rail מוט תלייה"
    expected = {"hardware.wardrobe_rail", "dimension.width", "dimension.height", "dimension.depth"}
    assert expected <= {t["id"] for t in lookup(text, calculation=True)}
    assert expected.isdisjoint(t["id"] for t in relevant_context(text)["terms"])
    assert "wardrobe_rail" in FRONT_ROLES


def test_repeated_views_do_not_duplicate_rail_counts():
    def rail(vid, n):
        return dict(role="wardrobe_rail", source=dict(view_id=vid, quantity=n, quantity_basis="visible_count"))
    req = dict(note("Две штанги"), concepts=["hardware.wardrobe_rail"])
    assert rail_count([], [req])[0] == 2
    assert rail_count([rail("v", 2), rail("v", 1), rail("other", 3)], [req])[0] == 3
    assert not rail_count([], [{**req, "polarity": "excluded"}])


def test_one_niche_needs_two_independent_axes_and_no_implied_back():
    reqs = [note("Ниша с дверкой и полками 70x40x15 см", "door_front", "cabinet_shelf"),
            note("400 mm", "carcass_top", ref="w"), note("700 mm", "carcass_side", ref="h")]
    assert not niche_dimensions(reqs[:2])
    assert not niche_dimensions(reqs + [note("500 mm", "carcass_top")])
    obj = dict(blocks=[], shared_parts=[dict(id="s", role="fixed_open_shelf", parts=[], review=[])])
    add_casework_fittings(dict(objects={"o": obj}), dict(understanding={"o": dict(source_requirements=reqs)}), {})
    rows = obj["shared_parts"][0]["parts"]
    assert {r["role"]: r["quantity"] for r in rows} == dict(door_front=1, hinge=2, cabinet_shelf=2, fixed_panel=2)
    shelf = rows[0]
    assert shelf["dimensions"]["width"]["mm"] == 150
    assert shelf["quantity_basis"] == "construction_assumption"


def test_raster_wardrobe_tiers_require_consistent_scale_and_total():
    rows = [note("2100 mm", value="Main height"), note("520", value="Upper height")]
    boxes = [(70, 270), (275, 1085)]
    assert [v["mm"] for v in door_tiers(rows, 2700, boxes, 2600, 1000).values()] == [520, 2100]
    assert not door_tiers(rows, 2550, boxes, 2600, 1000)
    assert not door_tiers(rows, 2700, boxes, 1600, 1000)


@pytest.mark.parametrize("vertical", [True, False])
def test_raster_ticks_local_axis_and_cad_isolation(tmp_path, vertical):
    image = np.full((300, 300), 255, np.uint8)
    cv2.line(image, (50, 150), (250, 150), 0, 2)
    for x in (50, 250):
        cv2.line(image, (x, 130), (x, 170), 0, 2)
    path = tmp_path / "test.png"
    cv2.imwrite(str(path), image.T if vertical else image)
    cell = dict(id="c", source="raster_cell", bbox=[20, 20, 40, 40])
    view = dict(view_id="v", page=1, width=300, height=300, candidates=[cell])
    label = dict(occurrence_id="t", source_refs=["ocr"], unit_basis="mm", original_text="400", value_mm=400,
                 normalized_bbox=dict(top_left_x=.48, top_left_y=.48, bottom_right_x=.52, bottom_right_y=.52))
    spans, rejected = raster_spans(path, view, [label], validated_view_spans)
    assert not rejected and len(spans) == 1
    assert spans[0]["axis"] == ("y" if vertical else "x")
    assert spans[0]["source_id"] == "t"
    assert not raster_spans(path, view, [label, dict(label, occurrence_id="q", value_mm=700)], validated_view_spans)[0]
    cell["source"] = "native"
    assert raster_spans(path, view, [label], validated_view_spans) == ([], [])
