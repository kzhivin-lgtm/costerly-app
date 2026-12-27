"""Local checks for Detection 13.4.1. No services required."""
from copy import deepcopy
from io import BytesIO
import json
from threading import Barrier
from types import SimpleNamespace

from PIL import Image, ImageDraw
import pytest

from agents import anthropic_adapter as adapter, compact_json
from agents import island_checks as checks, island_discovery as di, island_inventory as inv
from agents.detection_page_fusion import rectangle
from agents.island_layout import improved_sheet, layout_gaps, page_outlines, trace_edges
from island_fixture import card, sheet, run, mock_response


def drawing(*boxes):
    image = Image.new("L", (400, 300), "white")
    draw = ImageDraw.Draw(image)
    for box in boxes:
        draw.rectangle(box, outline="black", width=2)
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


def graphic(p, key, box):
    return dict(page_number=p, candidate_region_id=key, bbox=rectangle(box), basis="mistral_graphic_region")


def test_only_unique_graphic_pairs_merge_with_traceable_boxes():
    a = (20, 20, 120, 120)
    b = (25, 20, 125, 120)
    regions = [graphic(1, "m", a), graphic(2, "n", a)]
    package = dict(evidence=dict(graphic_regions=[dict(page_number=1, graphic_id="r", bbox=rectangle(b))]))
    frames = {p: dict(width=400, height=300) for p in (1, 2)}
    original = deepcopy(package)
    source = inv.build_pages(package, [], regions, frames)
    assert inv.wire(source[1])["cr"] == [["c1", (20, 20, 125, 120)]]
    pair = source[1]["cr"]["c1"]
    assert pair["sources"] == [["mistral_graphic_region", "m"], ["pdf", "r"]]
    assert pair["source_boxes"] == [a, b]
    assert source[2]["cr"]["c1"]["box"] == a
    assert package == original
    regions.append(graphic(1, "other", (26, 20, 126, 120)))
    assert len(inv.build_pages(package, [], regions, frames)[1]["cr"]) == 3


def test_padding_can_merge_but_a_neighbor_or_text_cannot():
    outer, inner = (20, 20, 220, 220), (30, 30, 210, 210)
    blank = drawing((40, 40, 190, 190))
    with_border = drawing((40, 40, 190, 190), (21, 21, 218, 218))
    for img, count in [(None, 3), (blank, 2), (with_border, 3)]:
        page = dict(size=(400, 300), cr={
            "c1": dict(box=outer, sources=[["mistral_graphic_region", "m"]]),
            "c2": dict(box=inner, sources=[["pdf", "r"]]),
            "c3": dict(box=(21, 21, 219, 219), sources=[["fusion_text_cluster", "words"]]),
        })
        inv.merge_graphics(page, img)
        assert len(page["cr"]) == count
        assert "c3" in page["cr"]


@pytest.mark.parametrize("field", ["region_count", "reading_count"])
def test_workload_splits_batches_without_trimming_any_page(field):
    limit = di.REGIONS_PER_BATCH if field == "region_count" else di.READINGS_PER_BATCH
    rows = [dict(p=p, images=[b"image"], sizes=[(50, 50)], text="ok", **{field: n})
            for p, n in enumerate([1, limit-1, 1, limit+1, 1, 2], 1)]
    batches = list(di.plan(rows, 15))
    assert [[r["p"] for r in group] for group in batches] == [[1, 2], [3], [4], [5, 6]]
    assert [r for group in batches for r in group] == rows


@pytest.mark.parametrize("verify, units", [(True, False), (False, True), (False, False)])
def test_stream_schema_preserves_page_zone_and_unit_keys_and_raw_duplicates(verify, units):
    jobs = [dict(p=10,z="p10z1"), dict(p=11,z="p11z2")]
    schema = inv.response_schema(jobs, verify=verify, units=units)
    options = dict(format=dict(type="json_schema", schema=adapter.strip_schema_for_claude(schema)))
    request, _ = adapter._prepare_stream_request(
        dict(model=di.REVIEW_MODEL, system=inv.contract(verify, units)[0], output_config=options),
        membership_stage=None,
    )
    wire, inverse = compact_json.prepare(request)
    assert wire == request and inverse is None
    key = "checks" if verify else "sheets"
    names = ["p10z1", "p11z2"] if verify else ["p10", "p11"]
    outgoing = wire["output_config"]["format"]["schema"]
    assert outgoing["properties"][key]["required"] == names
    assert ("dimension_unit" in outgoing["required"]) == units
    raw = '{"%s":{"%s":{},"%s":{}}}' % (key, names[0], names[0])
    msg = SimpleNamespace(content=[SimpleNamespace(type="text",text=raw)], stop_reason="end_turn")
    received = compact_json.restore(msg, inverse)
    result = json.loads(received.content[0].text, object_pairs_hook=di.unique_fields)
    assert result[key][names[0]] is None
    # Only the duplicate is invalidated. The caller retries missing/bad entries.
    bound = inv.bind_response(result, jobs, verify=verify)
    assert not inv.contract(verify, units)[2].is_valid(bound)


def test_parallel_replies_have_ordered_page_receipts(monkeypatch):
    monkeypatch.setattr(di, "IMAGE_LIMIT", 1)
    ready = Barrier(2, timeout=5)
    def answer(request):
        ready.wait()
        key, = request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
        return dict(sheets=[sheet(card(), p=int(key[1:]))])
    _, _, report = run(monkeypatch, [answer, answer], n=2)
    assert [r["page_numbers"] for r in report["calls"]] == [[1], [2]]
    assert [s["p"] for s in report["sheets"]] == [1, 2]


def test_same_layout_on_two_pages_does_not_trigger_a_retry(monkeypatch):
    boxes = [(25, 30, 135, 140), (201, 45, 315, 200)]
    regions = [graphic(p, str(j), b) for p in (1, 2) for j, b in enumerate(boxes)]
    sheets = [sheet(*(card(b=b) for b in boxes), p=p) for p in (1, 2)]
    _, _, r = run(monkeypatch, [dict(sheets=sheets)], n=2, regions=regions, images=[drawing(*boxes)]*2)
    assert len(r["calls"]) == 1
    assert not r["verification_calls"]
    assert all("accepted" not in row for row in r["layout_checks"].values())


@pytest.mark.parametrize("outcome", ["better", "same", "missing", "timeout"])
def test_only_failed_sheet_can_be_recovered_once(monkeypatch, outcome):
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    boxes = [(25, 30, 135, 140), (201, 45, 315, 200)]
    wrong = sheet(card(b=(10, 20, 380, 230)))
    correct = sheet(*(card(b=b) for b in boxes))
    pages = inv.build_pages({}, [], [graphic(1, str(j), b) for j, b in enumerate(boxes)],
                            {1:dict(width=400,height=300),2:dict(width=400,height=300)})
    calls = []
    def response(client, **request):
        keys = request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
        calls.append(keys)
        if len(calls) == 1:
            reply = [wrong, sheet(card(), p=2)]
        elif outcome == "timeout":
            raise TimeoutError("unavailable")
        else:
            reply = {"better":[correct], "same":[wrong], "missing":[]}[outcome]
        return mock_response(dict(sheets=reply), request["model"])
    report = dict(calls=[], delivery_errors=[], candidate_issues=[], votes=[])
    result = di.read_sheets(pages,[drawing(*boxes), drawing((20, 20, 120, 120))],{},response,report,False,None)
    assert calls == [["p1","p2"], ["p1"]]
    assert result == [correct if outcome == "better" else wrong, sheet(card(),p=2)]
    assert report["layout_checks"][1]["accepted"] == (outcome == "better")


def test_recovery_protects_existing_drawings_and_context():
    boxes = [(10+i*60,20,60+i*60,70) for i in range(4)]
    old = sheet(card(b=boxes[0]), card("heading",b=(1,220,170,240)))
    new = sheet(*(card(b=b) for b in boxes))
    page = dict(size=(400,300), ev=[], vectors=[])
    outlines = page_outlines(page, drawing(*boxes))
    assert len(outlines) == 4
    expected = sheet(*old["islands"], *new["islands"][1:])
    # A retry can omit the heading, the first drawing, or both. The initial
    # cards survive in their original order in every case.
    assert improved_sheet(old, new, outlines, page) == expected
    new["islands"].append(old["islands"][-1])
    assert improved_sheet(old, new, outlines, page) == expected
    new["islands"].pop(0)
    assert improved_sheet(old, new, outlines, page) == expected


def test_missing_measured_paths_do_not_require_provider_boxes():
    # Both end views are outside the only proposed region. Scale is page-local.
    page = dict(size=(800, 600), ev=[], vectors=[])
    boxes = [(80, 80, 160, 200), (80, 330, 160, 450)]
    for x, y, u, v in boxes:
        page["vectors"] += [(x,y,u,y), (u,y,u,v), (u,v,x,v), (x,v,x,y)]
        page["ev"] += [dict(text="90", box=[100,y-24,132,y-10]),
                       dict(text="120", box=[u+8,y+25,u+22,y+57])]
    measured = page_outlines(page, drawing())
    assert set(layout_gaps(sheet(), measured)) == set(boxes)
    page["cr"] = {"c1": dict(box=(300, 50, 700, 500))}
    assert page_outlines(page, drawing()) == measured
    old = sheet(card(b=(300,80,700,200)), card(b=(300,330,700,450)))
    new = sheet(card(b=(310,92,680,186)), card(b=(310,342,680,434)),
                *(card("side_elevation", b=b) for b in boxes))
    assert improved_sheet(old, new, measured, page) == sheet(*old["islands"], *new["islands"][2:])
    assert improved_sheet(old, sheet(card(b=(60,60,730,490))), measured, page) is None


def test_recovery_preserves_reading_extents_without_changing_raw_reply():
    a, b = (30,40,105,120), (180,40,220,120)
    page = dict(ev=[dict(box=[40,130,95,150], text="900")])
    original = sheet(card(b=a, bbox=[25,35,115,155]))
    trial = sheet(card(b=a, bbox=[25,35,112,134]), card(b=b))
    saved = deepcopy(trial)
    result = improved_sheet(original,trial,[dict(box=list(b),basis="measured_path")],page)
    assert result["islands"][0] == original["islands"][0]
    assert result["islands"][0]["core_bbox"] == list(a)
    assert trial == saved
    trial["islands"][1] = card(b=(199,79,201,81))
    assert improved_sheet(original, trial, [dict(box=b, basis="measured_path")], page) is None


def test_unclaimed_scan_is_reviewed_without_an_extra_discovery(monkeypatch):
    a, b = (25,30,135,140), (201,45,315,200)
    correction = dict(z="p1z1",action="correction",why="Separate end view",patch=sheet(card(b=b)))
    _, _, report = run(monkeypatch,[dict(sheets=[sheet(card(b=a))]),dict(checks=[correction])],
                       images=[drawing(a,b)])
    assert len(report["calls"]) == 1
    assert len(report["targets"]) == 1
    assert report["targets"][0]["reasons"] == ["missing"]
    assert not report["targets"][0]["cr"]
    assert not report["layout_checks"][1]["uncovered"]
    assert not report["review_pages"]
    assert len(report["sheets"][0]["islands"]) == 2


def test_unanswered_layout_gap_is_not_lost_or_retried_after_delivery(monkeypatch):
    a, b = (25,30,135,140), (201,45,315,200)
    _, _, report = run(monkeypatch,[
        dict(sheets=[sheet(card(b=a),p=2)]),
        dict(sheets=[sheet(card(b=a))]),
        dict(checks=[dict(z="p1z1",action="no_mistake",why="No change")]),
    ],n=2,images=[drawing(a,b),drawing(a)])
    assert [c["page_numbers"]for c in report["calls"]] == [[1,2],[1]]
    assert report["layout_checks"][1]["uncovered"]
    assert report["review_pages"] == [1]


def test_dimension_band_inside_envelope_does_not_become_a_missing_view():
    page = dict(size=(400,300),ev=[dict(text="12",box=[75,164,90,175]),
                                  dict(text="18",box=[125,164,140,175])])
    img = drawing((30,30,180,120),(30,150,180,194))
    marks = page_outlines(page,img)
    assert any(r["basis"]=="dimension_band" for r in marks)
    assert not layout_gaps(sheet(card(b=(30,30,180,120),bbox=[25,25,190,200])),marks)


def test_printed_edges_keep_dimensions_and_detached_graphics():
    page = dict(ev=[dict(text="200",box=(140,55,170,65)),
                    dict(text="110",box=(54,103,64,124))])
    border, core = (80,80,310,190), (30,30,360,260)
    view = card("section",b=core)
    gray,_ = checks.page_layers(drawing(border), (400,300))
    assert trace_edges([view],page,gray)
    assert view["bbox"] == list(core)
    assert view["core_bbox"] == [78,78,313,193]
    wide = card(b=core)
    gray,_ = checks.page_layers(drawing(border, (110,201,216,243)),(400,300))
    assert not trace_edges([wide],page,gray)
    assert wide["core_bbox"] == list(core)


def test_panel_can_follow_vertical_or_horizontal_rules_but_never_another_view():
    import numpy as np

    gray,_ = checks.page_layers(drawing((10,8,82,288), (10,65,82,164)),(400,300))
    for transpose in (False, True):
        def orient(b):
            return [b[1], b[0], b[3], b[2]] if transpose else list(b)
        image = np.ascontiguousarray(gray.T) if transpose else gray
        page = dict(ev=[dict(text="Project",box=orient((20,30,60,40)))])
        logo = card("title_block",b=orient((17,243,70,275)))
        assert not trace_edges([logo, card(b=orient((20,72,70,140)))],page,image)
        assert trace_edges([logo],page,image)
        assert logo["core_bbox"] == logo["bbox"] == orient((10,8,83,289))


def test_independently_measured_panels_trigger_a_merge_check_without_deleting_either():
    page = dict(ev=[dict(text="100", box=[90,100,113,112]),dict(text="110",box=[280,63,300,75])])
    gray,_ = checks.page_layers(drawing((25,30,170,224),(230,33,366,224)),(400,300))
    view = card(b=(20,20,370,227))
    merged = set()
    assert not trace_edges([view], page, gray, merged)
    assert merged == {0}
    assert view == card(b=(20,20,370,227))


def test_repeated_edge_assets_and_fragments_keep_their_own_observations():
    pages = {}
    for p in (1, 2, 3):
        pages[p] = dict(size=(400, 300), cr={
            "c1": dict(box=(50, 35, 340, 210), sources=[["mistral_graphic_region", "drawing"]]),
            "c2": dict(box=(60, 50, 64, 54), sources=[["pdf", f"P{p}-X9-I2"]]),
            "c3": dict(box=(p, 8, p + 14, 21), sources=[["pdf", f"P{p}-X8-I3"]]),
            "c4": dict(box=(390, 30, 399, 41), sources=[["pdf", f"P{p}-X{p + 12}-I2"]]),
        })
    inv.mark_context_graphics(pages)
    for item in pages.values():
        assert len(item["cr"]) == 4
        assert item["cr"]["c2"]["embedded_in"] == "c1"
        assert item["cr"]["c3"]["margin_asset"]
        assert "margin_asset" not in item["cr"]["c4"]


def test_nonempty_reason_cannot_dismiss_a_measured_drawing():
    page = dict(p=1, size=(400, 300), vectors=[(60, 50, 280, 50)],
                cr={"c1": dict(box=(50, 35, 340, 210), sources=[["pdf", "drawing"]])},
                ev=[dict(box=(70, 70, 95, 88), text="750"),
                    dict(box=(70, 120, 90, 135), text="260")])
    target = dict(z="p1z1", indices=[], cr=["c1"], reasons=["missing"])
    reason = dict(z="p1z1", action="no_mistake", why="Already present")
    failures = []
    result = checks.apply_checks(sheet(), page, {}, [target], [reason], failures)
    assert result["excluded"] == []
    assert failures == [dict(p=1, z="p1z1", reason="measured drawing still uncovered")]
    page["vectors"].clear()
    failures.clear()
    result = checks.apply_checks(sheet(), page, {}, [target], [reason], failures)
    assert not failures
    assert result["excluded"] == [dict(region_id="c1", why=reason["why"])]


def test_concurrent_verification_keeps_zone_and_receipt_order(monkeypatch):
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    barrier = Barrier(2, timeout=5)

    def answer(client, **request):
        barrier.wait()
        key, = request["output_config"]["format"]["schema"]["properties"]["checks"]["required"]
        return mock_response(dict(checks=[dict(z=key, action="no_mistake", why="Confirmed")]), request["model"])

    batches = [[dict(z=f"p{p}z1", p=p, text="verify", images=[drawing()])] for p in (1, 2)]
    report = {"verification_calls": []}
    results = list(di.request_batches(batches, answer, False, report, verify=True))
    assert [row["checks"][0]["z"] for _, row in results] == ["p1z1", "p2z1"]
    assert [c["zones"] for c in report["verification_calls"]] == [["p1z1"], ["p2z1"]]


def test_plan_is_published_before_discovery(monkeypatch):
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    events = []

    def stage(label, data=None):
        events.append((label, data))

    def answer(client, **request):
        assert [k for k, _ in events] == ["Processing plan prepared", "Discovery batch 1"]
        return mock_response(dict(sheets=[sheet(card())]), request["model"])

    pages = inv.build_pages({}, [], [], {1:dict(width=400, height=300)})
    report = dict(calls=[], delivery_errors=[], candidate_issues=[], votes=[])
    di.read_sheets(pages, [drawing()], {}, answer, report, False, stage)
    plan = events[0][1]
    assert plan["page_count"] == 1 and plan["discovery_workers"] == 2
    assert len(plan["discovery_batches_estimated_tokens"]) == 1
    assert plan["full_estimated_input_tokens"] > 0
