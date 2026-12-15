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


@pytest.mark.parametrize("kind,text,expected", [
    ("material", "Гардероб Ш185хВ235хГ55 см. Фанера.", (1850,2350,550)),
    ("finish", "Oak finish, D410 × W1370 × H840 mm", (1370,840,410)),
    ("other", 'ארון גובה 210 × רוחב 95 × עומק 48 ס"מ', (950,2100,480)),
])
def test_mixed_casework_caption_preserves_requirement_and_source(kind, text, expected):
    from copy import deepcopy

    row = dict(note(text, "carcass_side", "door_front", kind=kind, ref="caption"),
               scope="all_cabinets", value="W10 x H20 x D30 cm")
    original = deepcopy(row)
    result = envelope_notes([row])
    assert row == original
    assert tuple(result[k]["mm"] for k in ("width", "height", "depth")) == expected
    for dim in result.values():
        assert dim["refs"] == ["caption"]
        assert text[dim["source_offset"]:].startswith(dim["source_quote"])
        assert dim["basis"] == "source_note_dimension"


def test_caption_cannot_displace_dimension_or_resolve_conflicting_triples():
    caption = dict(note("Cabinet W120 × H90 × D48 cm, walnut", "carcass_top", kind="material"), scope="all_cabinets")
    other = dict(caption, quote="W130 × H90 × D48 cm")
    explicit = note("W150 × H100 × D50 cm", "carcass_side", ref="drawing")
    for rows in ([caption, explicit], [explicit, caption]):
        assert envelope_notes(rows) == envelope_notes([explicit])
    assert not envelope_notes([caption, other])
    assert not envelope_notes([explicit, dict(other, kind="dimension"), caption])
    for change in (dict(polarity="uncertain"), dict(polarity="excluded"), dict(polarity="alternative"),
                   dict(kind="exclusion"), dict(scope="unresolved"), dict(roles=["shared_worktop"]),
                   dict(roles=["drawer_front"]), dict(source_ref=""), dict(quote="Board 120 × 90 × 48 cm"),
                   dict(quote="W120 × H90 × D48"), dict(quote="W120 × H90 × H48 cm")):
        assert not envelope_notes([dict(caption, **change)])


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


def _body(roles=("drawer","drawer"), rows=3):
    boxes, faces, groups = [], [], []
    for i, role in enumerate(roles):
        group = []
        for j in range(rows):
            cid = f"c{i}_{j}"
            box = [i*300, j*100, (i+1)*300-2, (j+1)*100-2]
            boxes.append(dict(id=cid, source="raster_cell", bbox=box))
            faces.append(dict(role=role, view_id="v", candidate_id=cid, bbox_px=box))
            group.append(cid)
        groups.append(group)
    view = dict(view_id="v", width=900, height=500, page=1, object_id="o", candidates=boxes,
                bbox_normalized=[0,0,1,1])
    block = dict(id="B", basis="visible_front_band", positions=groups,
                 appearances=[dict(view_id="v",bbox=[0,0,300*len(roles)-2,rows*100-2])])
    return block, {"v":view}, faces


def _parts(block, views, faces):
    from use_cases.estimation_cb_geometry_parts import casework_parts
    sizes = {k: dict(value_mm=v, method="printed_dimension", sources=[])
             for k,v in dict(width=1251,height=700,depth=600).items()}
    return casework_parts(block, sizes, views, {}, faces)[0]


@pytest.mark.parametrize("roles,count", [
    (("drawer","drawer"),1), (("drawer","drawer","drawer"),2),
    (("hinged_door","hinged_door"),0), (("drawer","hinged_door"),1),
])
def test_divisions_are_per_opening_not_per_row(roles, count):
    block, views, faces = _body(roles)
    parts = _parts(block, views, faces)
    assert sum(p["quantity"] for p in parts if p["role"]=="drawer_bay_divider") == count
    if roles == ("drawer","drawer"):
        bottoms = [p for p in parts if p["role"]=="drawer_box_bottom"]
        assert len(bottoms) == 6
        assert {p["dimensions"]["width"]["mm"] for p in bottoms} == {574}


def test_confirmed_floor_support_reserves_height_once_and_respects_feet(tmp_path):
    from use_cases.cycle_facts.raster_casework import prepare_support
    for extra in (None, "separate_support", "plinth", "support_leg"):
        block, views, faces = _body()
        source = dict(view_id="v",bbox_normalized=[0,0,.68,.6])
        cues = [dict(role="floor_casework", source=source)]
        if extra:
            cues.append(dict(role=extra, source=source))
        obj = dict(planner=dict(blocks=[block]),front=dict(faces=faces,components=cues))
        prepare_support(obj,views,{"v":"Front elevation"},tmp_path,"file")
        parts = _parts(block,views,faces)
        heights = [p["dimensions"]["width"]["mm"] for p in parts if p["role"]=="plinth_visible_run"]
        assert heights == ([] if extra else [100])
        side = next(p for p in parts if p["role"]=="carcass_side")
        assert side["dimensions"]["length"]["mm"]+sum(heights)==700


def test_clear_gap_needs_floor_and_rejects_supports():
    from use_cases.cycle_facts.raster_casework import clear_gap
    image = np.full((500,600), 240, dtype=np.uint8)
    body = [40,100,560,300]
    assert not clear_gap(image,body)
    cv2.line(image,(0,440),(599,440),50,3)
    assert clear_gap(image,body)
    for start,end in [((100,300),(100,440)), ((40,380),(560,380))]:
        supported = image.copy()
        cv2.line(supported,start,end,30,5)
        assert not clear_gap(supported,body)


def test_contextual_render_must_match_the_same_drawer_grid():
    from copy import deepcopy
    from use_cases.cycle_facts.raster_casework import linked_suspension
    block, views, faces = _body()
    render = views["r"] = dict(deepcopy(views["v"]),view_id="r")
    obj = dict(front=dict(faces=faces+[dict(face,view_id="r") for face in faces]))
    image = np.full((500,900), 240, dtype=np.uint8)
    cv2.line(image,(0,440),(890,440),50,3)
    def read():
        return linked_suspension(block,obj,views,{"r":"Render","v":"Front elevation"},lambda vid:image)
    assert read()["view_id"] == "r"
    assert read()["drawer_evidence"] == {f"v:{f['candidate_id']}": f"r:{f['candidate_id']}" for f in faces}
    # An axonometric grid already deduplicated in Front still corroborates
    # the suspension. It never re-enters the physical drawer count.
    obj["front"]["faces"] = faces
    obj["front"]["audit"] = [dict(face, view_id="r", comparison_only=True) for face in faces]
    proof = linked_suspension(block, obj, views, {"r":"Axonometric view","v":"Front elevation"}, lambda vid:image)
    assert proof["view_id"] == "r" and len(obj["front"]["faces"]) == len(faces)
    assert not linked_suspension(block, obj, views, {"r":"Room plan","v":"Front elevation"}, lambda vid:image)
    obj["front"] = dict(faces=faces+[dict(face,view_id="r") for face in faces])
    render["object_id"]="foreign"
    assert not read()
    render["object_id"]="o"
    render["candidates"][0]["bbox"][3] = 44
    assert not read()


def test_raster_dimensions_surround_inset_bank_and_preserve_direct_measurements():
    from use_cases.cycle_facts.raster_casework import outer_measurements
    block, views, _ = _body()
    for c in views["v"]["candidates"]:
        c["bbox"] = [n+30 for n in c["bbox"]]
    block["appearances"][0]["bbox"] = [30,30,628,328]
    def ticks(axis, size, hi, mm):
        return dict(notation="raster_ticks", axis=axis, bounds=[1000*v/size for v in (15,hi)],
                    value_mm=mm, source_id="label-"+axis)
    plan = dict(blocks=[block])
    printed = dict(v=[ticks("x",900,645,1260),ticks("y",500,345,660)])
    projected = dict(value_mm=1196,method="scaled_projection")
    readings = dict(B=dict(width=projected))
    outer_measurements(plan,views,printed,readings)
    assert readings["B"]["width"]["value_mm"]==1260
    assert readings["B"]["height"]["value_mm"]==660
    readings["B"]["width"] = dict(value_mm=1265,method="printed_dimension")
    outer_measurements(plan,views,printed,readings)
    assert readings["B"]["width"]["value_mm"]==1265
    printed["v"].append(ticks("x",900,644,1258))
    readings = dict(B=dict(width=projected))
    outer_measurements(plan,views,printed,readings)
    assert readings["B"]==dict(width=projected)


def test_niche_uses_explicit_labels_and_excludes_only_unowned_context():
    reqs = [note("Niche with door and shelves 45x80x18 cm","cabinet_shelf","door_front"),
            note("450 mm","carcass_side",value="Niche width 450 mm",ref="w"),
            note("800 mm","carcass_side",value="Niche height 800 mm",ref="h")]
    assert niche_dimensions(reqs)[:3] == (450,800,180)
    assert not niche_dimensions(reqs[:2]+[dict(reqs[2],quote="700 mm")])
    for caption in (None,"mirror"):
        mirror=dict(id="m",role="mirror",source_refs=[dict(evidence="Partial mirror at edge of scene",source_text=caption)])
        inv=dict(objects=dict(o=dict(items=[mirror])))
        obj=dict(blocks=[],shared_parts=[dict(id="m",role="mirror",parts=[dict(role="mirror_glass",quantity=None)])])
        add_casework_fittings(dict(objects=dict(o=obj)),dict(understanding=dict(o=dict(source_requirements=reqs))),inv)
        roles = {p["role"] for s in obj["shared_parts"] for p in s["parts"]}
        assert ("mirror_glass" in roles) == bool(caption)
        if not caption:
            assert {"cabinet_shelf","hinge","door_front"} <= roles


def test_front_knobs_are_not_wardrobe_rails():
    def item(vid, n, evidence):
        return dict(role="wardrobe_rail",source=dict(view_id=vid,quantity=n,
                    quantity_basis="visible_count",evidence=evidence))
    rows = [item("closed",6,"Six red circles on closed doors"),item("open",3,"Rods carrying clothes")]
    assert rail_count(rows,[]) == (3,["open"],True)
    rows[0]["source"]["evidence"] = "Garment rails"
    assert rail_count(rows, [], closed_views={"closed"}) == (3, ["open"], True)


def test_wardrobe_gaps_are_per_row_and_independent_of_height():
    block, views, faces = _body(("hinged_door",)*3, rows=2)
    block["wardrobe"] = True
    doors = [p for p in _parts(block, views, faces) if p["role"] == "door_front"]
    for row in (doors[::2], doors[1::2]):
        widths = [p["dimensions"]["length"]["mm"] for p in row]
        assert sum(widths) + 2*5 == 1251
        assert max(widths)-min(widths) == 1
    block.pop("wardrobe")
    assert all(p["dimensions"]["length"]["mm"] is None for p in _parts(block, views, faces)
               if p["role"] == "door_front")


def test_wardrobe_explicit_leaves_keep_their_dimensions():
    from use_cases.estimation_cb_geometry_parts import casework_parts

    block, views, faces = _body(("hinged_door",)*2, rows=1)
    block["wardrobe"] = True
    sizes = {k: dict(value_mm=v, method="printed_dimension")
             for k,v in dict(width=1000, height=1100, depth=600).items()}
    printed = {"v": [dict(axis="x", bounds=[0, 298*1000/900], value_mm=480, source_id="door"),
                     dict(axis="y", bounds=[0, 98*1000/500], value_mm=1050, source_id="h")]}
    rows = casework_parts(block, sizes, views, printed, faces)[0]
    doors = [p["dimensions"] for p in rows if p["role"] == "door_front"]
    assert [d["length"]["mm"] for d in doors] == [480, 515]
    assert [d["width"]["mm"] for d in doors] == [1050, 1050]
    assert doors[0]["length"]["basis"] == "printed_dimension"
    solo, views, faces = _body(("hinged_door",), rows=1)
    solo["wardrobe"] = True
    door, = [p for p in _parts(solo, views, faces) if p["role"] == "door_front"]
    assert door["dimensions"]["length"]["mm"] == 1251


def test_wardrobe_linked_labels_need_owner_location_scale_and_unique_total():
    from tools.estimation_casework_geometry import finalize_critical_geometry
    from use_cases.estimation_casework_notes import wardrobe_tier_labels

    block, views, _ = _body(("hinged_door",)*2, rows=2)
    body = [0, 0, 500, 1200]
    block.update(wardrobe=True, interior_layout=dict(view_id="inner", bbox_px=body))
    block["appearances"][0]["bbox"] = body
    views["inner"] = dict(width=600, height=1200)
    plan = dict(objects=dict(o=dict(planner=dict(blocks=[block]))))
    sizes = {k:dict(value_mm=v, method="printed_dimension")
             for k,v in dict(width=1000,height=2500,depth=600).items()}
    geometry = dict(objects=dict(o=dict(blocks=[dict(block_id="B",measurements=sizes)])))
    def label(mm, y, x=.9):
        return dict(id=str(mm),object_id="o",view_id="inner",view_ids=["inner"],source_refs=["source"],
                    status="unbound", basis="printed_dimension", property="unknown", original_text=str(mm),
                    value_mm=mm, normalized_bbox=dict(top_left_x=x,bottom_right_x=x,top_left_y=y,bottom_right_y=y))

    labels = [label(400,.1),label(2000,.6),label(410,.6),label(405,.1,x=.5),
              dict(label(390,.1),object_id="other"),dict(label(395,.1),view_ids=["inner","other"])]
    assert finalize_critical_geometry(plan,geometry,source_measurements=labels) == [("o","B")]
    assert not finalize_critical_geometry(plan,geometry,source_measurements=labels)
    def tiers():
        return door_tiers([],2500,[(0,200),(200,1200)],1000,500,
                          labels=list(wardrobe_tier_labels(block,views,body)))
    assert [d["mm"] for d in tiers().values()] == [400,2000]
    assert "source" in tiers()[(0,200)]["refs"]
    block["wardrobe_labels"].append(label(410,.1))
    assert not tiers()


def test_niche_repeated_caption_preserves_roles_and_rejects_conflicts():
    text = "Niche with door and shelves 80x45x18 cm"
    caption = note(text, "carcass_side")
    shelf = note(text, "cabinet_shelf", kind="other")
    door = note(text, "door_front", kind="other")
    axes = [note("450 mm", "door_front", value="Width", ref="w"),
            note("800 mm", "door_front", value="Height", ref="h")]
    rows = [caption, shelf, door, *axes]
    expected = (450, 800, 180, ["ocr", "w", "h"], None)
    assert niche_dimensions(rows) == expected
    assert niche_dimensions(list(reversed(rows))) == expected
    assert niche_dimensions(rows + [dict(shelf, quantity=3)]) == (*expected[:4], 3)
    assert not niche_dimensions(rows + [dict(shelf, quantity=3), dict(shelf, quantity=4)])
    assert not niche_dimensions(rows + [note(text, "door_front", "cabinet_shelf", ref="other")])
    assert not niche_dimensions(rows + [note(text.replace("18 cm", "20 cm"), "door_front", "cabinet_shelf")])
    assert not niche_dimensions([caption, shelf, dict(door, source_ref="other"), *axes])

    obj = dict(blocks=[], shared_parts=[dict(id="s", role="fixed_open_shelf",
                                            parts=[dict(role="fixed_open_shelf", quantity=1)], review=[])])
    add_casework_fittings(dict(objects={"o": obj}), dict(understanding={"o": dict(source_requirements=rows)}), {})
    parts = obj["shared_parts"][0]["parts"]
    assert [(p["role"], p["quantity"]) for p in parts] == [
        ("cabinet_shelf", 3), ("fixed_panel", 2), ("door_front", 1), ("hinge", 2)]
    assert parts[0]["dimensions"]["width"]["mm"] == 180


def test_split_niche_caption_requires_same_source_and_independent_axes():
    rows = [note("Ниша с полками и дверкой 70x40x15 см","fixed_panel"),
            note("с полками","cabinet_shelf",kind="other"),
            note("дверкой","door_front",kind="other"),
            note("400 mm","fixed_panel",value="Width of niche",ref="w"),
            note("700 mm","fixed_panel",value="Height of niche",ref="h")]
    assert niche_dimensions(rows)[:3] == (400,700,150)
    for change in (dict(source_ref="other"),dict(quote="another door"),dict(polarity="excluded")):
        assert not niche_dimensions(rows[:2]+[dict(rows[2],**change)]+rows[3:])
    assert not niche_dimensions(rows[:-1]+[dict(rows[-1],value="Height of fixed panel")])
    assert not niche_dimensions(rows+[dict(rows[-1],quote="800 mm")])
    assert not niche_dimensions(rows[:1]+rows[2:])


def test_two_bay_interior_uses_its_own_opening_and_full_span_boards():
    from use_cases.cycle_facts.raster_casework import interior_layout
    from use_cases.estimation_native_casework import recover_raster_shelves

    block, views, faces = _body(("hinged_door","hinged_door"), rows=1)
    block["appearances"][0]["bbox"] = [0,0,600,700]
    cells = [dict(id="a",source="raster_cell",bbox=[50,50,345,180]),
             dict(id="b",source="raster_cell",bbox=[355,50,650,180])]
    views["inner"] = dict(views["v"],view_id="inner",width=700,height=800,candidates=cells)
    block["interior_drawers"] = [dict(view_id="inner",contour_id=c["id"]) for c in cells]
    for c in cells:
        faces.append(dict(role="drawer",view_id="inner",candidate_id=c["id"],bbox_px=c["bbox"]))
    image = np.full((800,700),255,np.uint8)
    cv2.line(image,(50,750),(650,750),20,4)
    cv2.line(image,(50,180),(650,180),20,4)
    cv2.line(image,(50,420),(350,420),20,4)
    cv2.line(image,(375,390),(625,390),20,4)  # Short rod, not a board.
    assert interior_layout(block,views,lambda _:image) is None
    cv2.line(image,(350,50),(350,750),20,4)
    layout = block["interior_layout"] = interior_layout(block,views,lambda _:image)
    assert layout["bays"]==2 and len(layout["shelves"])==3
    rows = _parts(block,views,faces)
    assert sum(p["quantity"] for p in rows if p["role"]=="carcass_divider")==1
    assert [p["dimensions"]["width"]["mm"] for p in rows if p["role"]=="drawer_box_bottom"]==[574,574]
    inventory = dict(objects=dict(o=dict(items=[dict(id="B",children=[])])))
    parts = dict(objects=dict(o=dict(blocks=[dict(block_id="B",parts=rows)],shared_parts=[])))
    analyze = dict(objects=dict(o=dict(planner=dict(blocks=[block]))))
    for _ in range(2):
        recover_raster_shelves(parts,inventory,analyze,views)
        assert [p["dimensions"]["length"]["mm"] for p in rows if p["role"]=="cabinet_shelf"]==[600]*3


def test_pending_interior_does_not_change_exterior_wardrobe_eligibility():
    from tools.probe_estimation_v8_native_blocks import wardrobe_layout

    pair = dict(group_id_a="v", group_id_b="inner")
    source = dict(islands=[dict(island_id="inner", detection_view_kind="interior_view")],
                  accepted_observations=[dict(pair, evidence_type="matching_topology")],
                  dimension_correspondences=[dict(pair, evidence_facts=[dict(evidence_type="dimension_equality")]*2)])
    cells = [dict(id=str(i), source="raster_cell", bbox=[150*i,0,150*i+145,500]) for i in range(2)]
    views = {v: dict(candidates=[dict(c) for c in cells]) for v in ("v", "inner")}
    faces = [dict(view_id="v", role="hinged_door", candidate_id=c["id"]) for c in cells]
    faces += [dict(view_id="inner", role=role, candidate_id=str(i))
              for i, role in enumerate(["drawer","unresolved_front"])]

    def result(name="Wardrobe"):
        return wardrobe_layout(source, views, {"v":"Front elevation","inner":"Other"}, faces, dict(name=name))

    assert result() == ("v", [dict(view_id="inner", contour_id="0")])
    assert result("Kitchen") is None
    faces[-2]["role"] = "unresolved_front"
    assert result() == ("v", [])
    faces[-2]["role"] = "hinged_door"
    assert result() is None
    faces[-2]["role"] = "drawer"
    views["inner"]["candidates"][0]["source"] = "cad"
    assert result() is None
    views["inner"]["candidates"][0]["source"] = "raster_cell"
    source["dimension_correspondences"].clear()
    assert result() is None


@pytest.mark.parametrize("case", ["matching", "no_handle", "different_position", "conflicting", "no_peer"])
def test_pending_bay_needs_matching_drawer_and_pull(case):
    from use_cases.cycle_facts.raster_casework import _wardrobe_interior
    from use_cases.estimation_cb_parts_coverage import _object_coverage

    block, views, exterior = _body(("hinged_door","hinged_door"), rows=1)
    block["appearances"][0]["bbox"] = [0,0,600,700]
    cells = [dict(id="a",source="raster_cell",bbox=[50,50,345,180]),
             dict(id="b",source="raster_cell",bbox=[355,50,650,180])]
    views["inner"] = dict(views["v"], view_id="inner", width=700, height=800, candidates=cells)
    known = 0 if case=="no_peer" else 1
    rows = [dict(view_id="inner", contour_id=c["id"]) for c in cells]
    block.update(interior_drawers=rows[:known], interior_candidates=rows[known:])
    faces = [dict(view_id="inner", candidate_id=c["id"], bbox_px=c["bbox"], evidence="bar handle",
                  role="drawer" if i<known else "unresolved_front") for i,c in enumerate(cells)]
    if case=="conflicting":
        faces[1]["evidence"] = "hinged door handle"
    planner = dict(non_grouped_front_observations=faces[known:])
    obj = dict(front=dict(faces=faces), planner=planner)
    image = np.full((800,700),255,np.uint8)
    cv2.line(image,(50,750),(650,750),20,4)
    cv2.line(image,(350,50),(350,750),20,4)
    cv2.rectangle(image,(174,80),(222,86),20,-1)
    if case!="no_handle":
        y = 120 if case=="different_position" else 80
        cv2.rectangle(image,(479,y),(527,y+6),20,-1)
    layout = _wardrobe_interior(block, obj, views, lambda _: image)
    assert layout["bays"] == 2
    count = 2 if case=="matching" else known
    assert len(layout["drawer_bays"]) == len(block["interior_drawers"]) == count
    assert len(planner["non_grouped_front_observations"]) == 2-count
    if case=="matching":
        assert faces[1]["comparison_ref"] == "inner:a"
        assert faces[1]["original_role"] == "unresolved_front"
        block["interior_layout"] = layout
        planner["blocks"] = [block]
        parts = _parts(block, views, exterior + faces)
        coverage = _object_coverage(obj, dict(blocks=[dict(block_id="B", parts=parts)], shared_parts=[]))
        assert [c["status"] for c in coverage["components"]] == ["represented", "represented"]
    else:
        assert faces[1]["role"] == "unresolved_front"


@pytest.mark.parametrize("case", ["duplicate", "measured", "other_view", "annotation", "several", "other_block", "kitchen"])
def test_only_inferred_plinth_on_same_cabinet_is_merged(case):
    from use_cases.estimation_casework_notes import _merge_plinth_kit

    owner = dict(id="B", floor_casework=True, wardrobe=case!="kitchen", appearances=[dict(view_id="v")])
    run = dict(role="plinth_visible_run", dimensions={k:dict(mm=v) for k,v in
               dict(length=2000,width=80,thickness=18).items()})
    kit = dict(role="plinth_kit", quantity=1, dimensions=dict(length=dict(mm=700 if case=="measured" else None),
               thickness=dict(mm=None), width=dict(basis="construction_assumption")))
    obj = dict(blocks=[dict(block_id="B", parts=[run])], shared_parts=[dict(id="p",role="plinth",parts=[kit])])
    ref = dict(view_id="other" if case=="other_view" else "v", quantity=1, quantity_basis="visible_count",
               source_text="Side plinth" if case=="annotation" else None)
    item = dict(id="p",role="plinth",source_refs=[ref],quantity=2 if case=="several" else 1,
                attached_block_ids=["C"] if case=="other_block" else [])
    finding = dict(candidate_owner_ids=["p"])
    inventory = dict(items=[item],source_review_findings=[finding])
    _merge_plinth_kit(obj, inventory, dict(blocks=[owner]))
    assert bool(obj["shared_parts"]) == bool(inventory["items"]) == (case!="duplicate")
    assert finding["candidate_owner_ids"] == (["B"] if case=="duplicate" else ["p"])
    assert obj["blocks"][0]["parts"] == [run]


@pytest.mark.parametrize("case", ["context", "caption", "cabinet", "measured", "other_view", "attached", "callout"])
def test_niche_excludes_only_independently_confirmed_shower_glass(case):
    reqs = [note("Ниша с дверкой и полками 70x40x15 см", "door_front", "cabinet_shelf"),
            note("400 mm", "carcass_top", ref="w"), note("700 mm", "carcass_side", ref="h")]
    if case=="caption":
        reqs.append(note("glass door", "door_front"))
    review = dict(form="panel", evidence="shower enclosure", view_ids=["other" if case=="other_view" else "v"])
    panel = dict(role="glass_panel", quantity=1, construction_review=review,
                 dimensions=dict(length=dict(mm=400 if case=="measured" else None)))
    obj = dict(blocks=[], shared_parts=[dict(id="s", role="fixed_open_shelf", parts=[], review=[]),
                                      dict(id="g",role="glazed_zone",parts=[panel])])
    ref = dict(view_id="v", quantity_basis="visible_count", quantity=1,
               evidence="cabinet glass" if case=="cabinet" else "shower screen",
               source_text="Glass" if case=="callout" else None)
    item = dict(id="g", role="glazed_zone", quantity=1, source_refs=[ref], children=[],
                attached_block_ids=["B"] if case=="attached" else [])
    finding = dict(candidate_owner_ids=["g"])
    inventory = dict(items=[item],source_review_findings=[finding])
    add_casework_fittings(dict(objects={"o":obj}),dict(understanding={"o":dict(source_requirements=reqs)}),
                          dict(objects={"o":inventory}))
    if case=="context":
        assert finding["candidate_owner_ids"] == [] and finding["disposition"] == "context_only"
        assert obj["context_only"][0]["sources"] == [ref]
        assert len(obj["shared_parts"]) == 1
        assert "door_front" in [p["role"] for p in obj["shared_parts"][0]["parts"]]
    else:
        assert item in inventory["items"] and obj["shared_parts"][1]["parts"] == [panel]
