"""Haiku verification on saved page geometry with synthetic pictures, no network."""
from io import BytesIO
import json

from PIL import Image, ImageDraw
import pytest

from agents import island_checks as checks, island_discovery as di
from agents.detection_page_fusion import rectangle
from island_fixture import card, run, sheet


def text(value, b):
    return dict(text=value, fact_id="fact", page_number=1, bbox=rectangle(b), source="native_pdf_text")


def region(b, basis="fusion_text_cluster"):
    return dict(candidate_region_id="region", page_number=1, bbox=rectangle(b), basis=basis)


def drawing(*rects):
    paper = Image.new("RGB", (400, 300), "white")
    pen = ImageDraw.Draw(paper)
    for rect in rects:
        pen.rectangle(rect, outline="black", width=2)
    out = BytesIO()
    paper.save(out, "PNG")
    return out.getvalue()


def decode(req):
    return [json.loads(x["text"].split("\n", 1)[1]) for x in req["messages"][0]["content"]
            if x["type"] == "text"]


def keep(req):
    return dict(checks=[dict(z=d["zone"]["z"], action="no_mistake", why="Already shown")
                        for d in decode(req)])


def test_many_zones_share_one_sheet_and_only_failed_key_retries(monkeypatch):
    calls = []
    regions = [region([10 + 35*i, 10, 32 + 35*i, 42], "pdf") for i in range(10)]
    for i, r in enumerate(regions):
        r["candidate_region_id"] = str(i)

    def first(req):
        checks = keep(req)["checks"]
        return dict(checks=checks[:5] + checks[6:])

    _, _, report = run(monkeypatch, [dict(sheets=[sheet()]), first, keep], regions=regions, calls=calls)
    one, two = report["verification_calls"]
    assert one["zones"] == [f"p1z{i}" for i in range(1, 11)]
    assert one["image_count"] == 11
    assert two["zones"] == ["p1z6"] and two["image_count"] == 2
    assert len(report["checks"]) == 10 and not report["verification_failures"]
    local = report["validation_timings"][1]
    assert local["zones"] == 10
    assert all(local[k] >= 0 for k in ("layout_seconds", "inspection_seconds", "input_seconds", "finalize_seconds"))


def test_verification_grammar_batches_keep_all_zones_and_page_context(monkeypatch):
    from agents import anthropic_adapter
    from island_fixture import mock_response

    monkeypatch.setattr(anthropic_adapter, "get_anthropic_client", lambda: object())
    rows = [dict(p=p, z=f"p{p}z{i}", images=[drawing(), drawing()],
                 sizes=[(400, 300), (400, 300)], text="zone")
            for p, count in [(1, 2), (2, 21), (3, 3)] for i in range(1, count + 1)]
    batches = list(di.plan(rows, 0))
    assert [len(batch) for batch in batches] == [12, 12, 2]
    assert sum(batches, []) == rows

    def answer(client, **request):
        checks = request["output_config"]["format"]["schema"]["properties"]["checks"]
        keys = checks["required"]
        assert set(checks["properties"]) == set(keys) and len(keys) <= 12
        return mock_response(dict(checks=[dict(z=z, action="no_mistake", why="Confirmed")
                                          for z in keys]), request["model"])

    report = {"verification_calls": []}
    results = list(di.request_batches(batches, answer, report, verify=True))
    assert [v["z"] for _, reply in results for v in reply["checks"]] == [r["z"] for r in rows]
    assert [call["image_count"] for call in report["verification_calls"]] == [14, 14, 3]
    # Ordinary Discovery page planning has no keyed zone decision branches.
    regular = [dict(p=i, text="sheet", images=[], sizes=[]) for i in range(1, 16)]
    assert list(di.plan(regular, 0)) == [regular]


def test_planner_recounts_the_full_sheet_on_a_new_batch(monkeypatch):
    rows = [dict(p=1, z=f"p1z{i}", images=[bytes(200), bytes(12)],
                 sizes=[(30, 28), (28, 28)], text="z") for i in range(7)]
    monkeypatch.setattr(di, "REQUEST_BYTES", 660)
    parts = list(di.plan(rows, 0))
    assert [len(b) for b in parts] == [3, 3, 1]
    assert sum(parts, []) == rows
    monkeypatch.setattr(di, "REQUEST_BYTES", 28_000_000)
    monkeypatch.setattr(di, "CONTEXT_TARGET", 21000)
    for row in rows:
        row["text"] = "x" * 1200
    assert [len(b) for b in di.plan(rows, 0)] == [2, 2, 2, 1]


@pytest.mark.parametrize("kind", ["unknown", "technical_3d", "section"])
def test_local_exact_duplicate_preserves_reading_and_type(monkeypatch, kind):
    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card(kind), card(kind))])],
                       facts=[text("walnut", [36, 35, 60, 50])])
    assert not report["verification_calls"] and len(report["islands"]) == 1
    view = next(iter(report["islands"].values()))
    assert view["ev"] and view["t"] == kind
    assert report["repairs"][0]["reason"] == "exact_duplicate"


def test_unambiguous_label_finishes_locally_without_changing_core(monkeypatch):
    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card("title_block"))])],
                       facts=[text("Sheet", [14, 38, 55, 56])])
    v = report["sheets"][0]["islands"][0]
    assert not report["targets"] and v["bbox"] == [14, 20, 120, 120]
    assert report["validation_timings"][1]["input_seconds"] == 0
    assert report["validation_timings"][1]["zones"] == 0
    assert v["core_bbox"] == [20, 20, 120, 120]


@pytest.mark.parametrize("retry", [False, True])
def test_unrepresented_framed_note_reaches_review_and_is_retained(monkeypatch, retry):
    def answer(req):
        z = decode(req)[0]["zone"]
        assert z["framed_note"] and z["reasons"] == ["missing"]
        patch = sheet(card("text_notes", z["box"]))
        return dict(checks=[dict(z=z["z"], action="correction", patch=patch, why="Separate framed text")])

    replies = [dict(sheets=[sheet(card())]), *([keep] if retry else []), answer]
    _, _, r = run(monkeypatch, replies,
                  facts=[text("Separate note", [213, 224, 327, 239])],
                  images=[drawing((20, 20, 120, 120), (193, 211, 372, 257))])
    assert not r["verification_failures"]
    assert [v["t"] for v in r["sheets"][0]["islands"]] == ["front_elevation", "text_notes"]


def test_covered_stamp_cell_and_text_cluster_do_not_create_more_islands(monkeypatch):
    s = sheet(card("title_block"), excluded=[dict(region_id="c1", why="Already printed here")])
    for basis in ["pdf", "fusion_text_cluster"]:
        _, _, r = run(monkeypatch, [dict(sheets=[s])], regions=[region([45,30,88,60], basis)],
                      facts=[text("Scale", [50,35,72,54])])
        assert not r["targets"] and len(r["islands"]) == 1


def test_dimension_padding_cannot_spawn_a_second_view(monkeypatch):
    original = card("section", b=(100, 30, 200, 220))
    other = card("section", b=(241, 32, 367, 218))

    def invalid(req):
        z = decode(req)[0]["zone"]
        assert z["reasons"] == ["association"]
        assert z["before"]["islands"] == [original]
        assert z["read_only"] == [["section", other["core_bbox"]]]
        return dict(checks=[dict(z=z["z"], action="correction", why="Another view",
                                 patch=sheet(original, card(b=(150, 33, 192, 110))))])

    _, _, r = run(monkeypatch, [dict(sheets=[sheet(original, other)]), invalid, keep],
                  regions=[region([161, 35, 240, 97])], facts=[text("210", [211, 40, 224, 55])])
    assert [r["reason"] for r in r["verification_issues"]] == ["boundary correction changes island count"]
    assert len(r["islands"]) == 2 and not r["verification_failures"]


def test_group_only_signals_for_one_uncovered_outline():
    g = (45, 50, 85, 98)
    a = ("missing", (30, 40, 123, 134), set(), {"r"})
    b = ("missing", (45, 43, 89, 150), set(), set())
    assert checks._one_gap([a, b], [g]) == [("missing", (30,40,123,150), set(), {"r"})]
    assert checks._one_gap([a, b], [g, (90, 50, 102, 98)]) == [a, b]


def test_text_only_region_may_be_a_note_but_cannot_be_a_drawing(monkeypatch):
    b = [110, 90, 192, 145]

    def answer(req):
        z = decode(req)[0]["zone"]
        assert z["text_only"]
        return dict(checks=[dict(z=z["z"], action="correction", patch=sheet(card(b=b)), why="New view")])

    _, _, r = run(monkeypatch, [dict(sheets=[sheet()]), answer, keep],
                  facts=[text("Finish", [117, 110, 175, 125])], regions=[region(b)])
    assert r["verification_issues"][0]["reason"] == "text alone cannot create a graphic view"
    assert not r["islands"] and not r["review_pages"]


def test_new_island_follows_one_matching_contour_only():
    from agents.island_geometry import finish_additions

    frame = [20, 24, 120, 124]
    window = {0: [15, 18, 124, 130]}
    core = [21, 57, 120, 124]
    page = dict(ev=[], cr={})
    for gaps, neighbours in (([frame, [17, 17, 120, 124]], []),
                             ([frame], [card(b=(25, 24, 60, 47))]),
                             ([[1, 1, 185, 146]], [])):
        a = card("section", b=core)
        assert not finish_additions([a, *neighbours], page, window, gaps)
        assert a["core_bbox"] == core
    a = card("section", b=core, bbox=[10, 57, 122, 155])
    assert finish_additions([a], page, window, [frame])[0]["reason"] == "missing_outline"
    assert a["core_bbox"] == frame and a["bbox"] == [10, 24, 122, 155]


@pytest.mark.parametrize("rotate", [False, True])
def test_reviewed_dimension_chain_stays_with_its_single_view(rotate):
    from agents.island_envelopes import finish_dimensions

    def box(x, y, w, h):
        return [y, x, h, w] if rotate else [x, y, w, h]

    page = dict(cr={}, ev=[
        dict(id="a", text="15", box=box(24, 115, 48, 127)),
        dict(id="b", text="25", box=box(71, 115, 94, 127)),
        dict(id="c", text="40", box=box(46, 140, 68, 152)),
        dict(id="d", text="45", box=box(46, 165, 66, 177)),
    ])
    window = {0: box(10, 10, 100, 160)}
    for neighbours, gaps in (([card(b=box(25, 139, 90, 170))], []), ([], [box(40, 116, 60, 119)])):
        view = card(b=box(10, 10, 100, 100))
        assert not finish_dimensions([view, *neighbours], page, window, gaps)
        assert view["bbox"] == view["core_bbox"]
    view = card(b=box(10, 10, 100, 100))
    assert finish_dimensions([view], page, window, [])
    assert view["bbox"] == box(10, 10, 100, 152)
    assert view["core_bbox"] == box(10, 10, 100, 100)
    assert view["ev"] == ["a", "b", "c"]


def test_automatic_extension_cannot_cross_unrelated_evidence():
    from agents.island_envelopes import finish_dimensions

    v = card()
    pending = dict(cr={}, ev=[dict(id="n", text="120", box=[40, 125, 66, 142]),
                               dict(id="x", text="unrelated instruction", box=[80, 125, 118, 141])])
    assert not finish_dimensions([v], pending, {0: [10, 10, 150, 155]}, [])
    assert v["bbox"] == v["core_bbox"]


@pytest.mark.parametrize("rotate", [False, True])
def test_missing_view_can_keep_its_scale_and_caption_without_growing_the_core(rotate):
    from agents.island_geometry import finish_additions

    def box(x, y, w, h):
        return [y, x, h, w] if rotate else [x, y, w, h]

    core = box(120, 20, 230, 145)
    page = dict(cr={}, ev=[
        dict(id="caption", text="Corner", box=box(171, 182, 210, 198)),
        dict(id="scale", text="1:5", box=box(153, 202, 174, 214)),
    ])
    v = card("unknown", b=core)
    assert finish_additions([v], page, {0: core}, [])
    assert v["core_bbox"] == core and v["bbox"] == box(120, 20, 230, 214)
    for nearby in (card(b=box(154, 151, 191, 166)), card(b=box(125, 219, 200, 287))):
        a = card("unknown", b=core)
        assert not finish_additions([a, nearby], page, {0: core}, [])
        assert a["bbox"] == core


def test_unconfirmed_framed_text_cannot_disappear_after_a_retry(monkeypatch):
    _, _, r = run(monkeypatch, [dict(sheets=[sheet(card())]), keep, keep],
                  facts=[text("Separate note", [213, 224, 327, 239])],
                  images=[drawing((20, 20, 120, 120), (193, 211, 372, 257))])
    assert [c["zones"] for c in r["verification_calls"]] == [["p1z1"], ["p1z1"]]
    assert r["verification_failures"] == r["verification_issues"]
    assert r["review_pages"] == [1] and len(r["islands"]) == 1


@pytest.mark.parametrize("closed,has_label", [(True, False), (False, False), (True, True)])
def test_recovered_core_completes_only_unlabelled_closed_paths(closed, has_label):
    from agents.island_geometry import finish_additions

    core = [40, 40, 250, 160]
    v = card("top_view", b=core, bbox=[15, 16, 265, 240])
    path = [(50, 120), (80, 120), (80, 180), (50, 180), (50, 120)]
    if not closed:
        path.pop()
    page = dict(cr={}, ev=[dict(id="outer", box=[85, 175, 110, 191], text="90")],
                vectors=[(*a, *b) for a, b in zip(path, path[1:])])
    if has_label:
        page["ev"].append(dict(id="value", box=[54, 165, 78, 176], text="140"))
    finish_additions([v], page, {0: core}, [])
    assert v["core_bbox"] == ([40, 40, 250, 180] if closed and not has_label else core)
    assert v["bbox"] == [15, 16, 265, 240]
