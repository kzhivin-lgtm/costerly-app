"""Integration samples for the local Membership evidence and the model boundary. No provider or PDFs required."""

import json
from io import BytesIO
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from PIL import Image
from test_detection15 import answer, decision

from agents.candidate_queue import CandidatePairQueue
from agents.detection_page_fusion import rectangle
from agents.membership_decisions import (
    MembershipCoverageError,
    require_coverage,
    resolve,
)
from agents.membership_evidence import (
    assembly,
    compute,
    measurements,
    observations,
    pipeline,
    receipt,
    structure,
)
from agents.membership_input import pair_lines, worklist


def drawing(boxes, pixels, texts=(), *, vectors=False):
    catalog = {
        u: dict(
            group_id=u, page_number=1, representation_kind="unknown", role="Product View", bbox=rectangle(b)
        )
        for u, b in boxes.items()
    }
    queue = CandidatePairQueue(list(catalog.values()), [("a", "b")], [], [])
    facts = [
        dict(
            page_number=1,
            text=s,
            bbox=rectangle(b),
            fact_id=f"SF{i}",
            coordinate_basis="page",
            island_ids=[],
            location="within_view",
            visual_group_id=None,
        )
        for i, (s, b) in enumerate(texts)
    ]
    png = BytesIO()
    Image.fromarray(pixels).save(png, format="PNG")
    im = png.getvalue()
    dim = SimpleNamespace(
        ledger={},
        page_scales={},
        projection_marks={"SF1": ["triangle", [61, 46, 80, 64]]} if vectors else {},
    )
    data = compute(
        catalog=catalog,
        technical=list(catalog),
        queue=queue,
        graph={"dimension_similarity_candidates": [dict(group_id_a="a", group_id_b="b")]},
        inventory=[],
        dimensions=dim,
        readings=facts,
        projections=[],
        frames={1: dict(fusion_dimensions=dict(width=pixels.shape[1], height=pixels.shape[0]))},
        images=[im],
        originals={},
        strokes=[],
        content=im,
    )
    return data, queue, catalog


def test_missing_localization_cannot_prove_a_contact_or_register_a_measurement():
    assert measurements.locate({"b": None, "vec": [(0, 1, 7, 4)]}, [], True) is None
    empty = np.empty((0, 10), np.uint8)
    raw, marks, rails, joints = pipeline.observe_tile(empty, [0, 10, 10, 11], [], "off")
    assert not raw and not marks["clean"] and not any(rails) and not any(joints["contacts"])
    assert not list(structure.linework(empty, [0, 10, 10, 11]))


def test_localized_documentary_signal_reaches_wire_and_receipt_once():
    data, q, catalog = drawing(
        {"a": (30, 30, 190, 150), "b": (330, 30, 490, 150)},
        np.full((220, 520), 255, np.uint8),
        [("Plan", (45, 154, 105, 168)), ("C", (63, 49, 75, 61)), ("Elevation C", (340, 152, 470, 167))],
        vectors=True,
    )
    pairs = worklist(q)
    assert data.graph["links"] == [("a", "b")]
    fields = observations(data, pairs)
    assert fields["Q001"]["document"] and fields["Q001"]["provisional"]
    audit = json.loads(json.dumps(receipt(data, pairs)))
    assert audit["by_pair"]["Q001"]["documentary"][0]["refs"]
    body = "\n".join(pair_lines(q, {("a", "b"): dict(group_id_a="a")}, pairs, fields))
    assert body.count('"Q001"') == 1 and "SF1" not in body and "Elevation C" not in body
    with pytest.raises(ValueError):
        observations(data, {})

    def accepted(response):
        return resolve(
            response, pairs=pairs, catalog=catalog, notes=[], inventory=[], marks={}, provisional=data
        )

    positive = accepted(answer("ab", [decision("Q001", "a", "b")]))
    assert len(positive.edges) == 1 and positive.coverage["complete"]
    confirmed = accepted(answer("ab", [decision("Q001", "a", "b", "confirm")]))
    assert confirmed.coverage["complete"]
    assert confirmed.edges[0]["evidence_facts"][0]["evidence_type"] == "Documentary Relations"
    assert fields["Q001"]["document"][0][3] in confirmed.edges[0]["evidence_facts"][0]["observation"]
    empty = decision("Q001", "a", "b", "no_direct_link", observation="")
    unexplained = accepted(answer([], [empty], unrelated="ab"))
    with pytest.raises(MembershipCoverageError, match="missing_or_invalid_evidence"):
        require_coverage(unexplained)
    for verdict in ("no_direct_link", "incompatible"):
        row = decision("Q001", "a", "b")
        row.update(verdict=verdict)
        row["first"]["observation"] = "The label C identifies a section on a different sheet."
        negative = accepted(answer([], [row], unrelated=list("ab")))
        assert not negative.edges and negative.coverage["complete"]
    with pytest.raises(MembershipCoverageError):
        require_coverage(accepted(answer([], [], unrelated=list("ab"))))


@pytest.mark.parametrize("gap", [0, 14])
def test_actual_rail_contact_is_required_for_structure(gap):
    image = np.full((820, 1024), 255, np.uint8)
    for y, direction in ((202, -1), (507, 1)):
        for yy in (y, y - 6 * direction):
            cv2.line(image, (135, yy), (817, yy), 0)
        for x in (253, 427, 629):
            for z in (x, x + 6):
                start = y - gap if direction < 0 else y
                cv2.line(image, (z, start), (z, y + direction * (86 if direction < 0 else 99)), 0)
    r, q, _ = drawing({"a": (70, 22, 950, 323), "b": (70, 400, 950, 775)}, image)
    item = observations(r, worklist(q))["Q001"]
    assert bool(item.get("joint")) == (gap == 0)
    assert not r.native


def test_cross_sheet_registration_matches_three_nested_spans_once():
    groups = {u: dict(p=i, box=[0, 0, 1800, 1800]) for i, u in enumerate("ab", 1)}
    q = {"a": [], "b": []}
    for u, axis, factor, start in [("a", 0, 0.33, 350), ("b", 1, 0.5, 300)]:
        for j, z in enumerate((320, 690, 1270)):
            x = round(start + factor * z / 2)
            t = 200 + j * 40
            box = [x - 13, t - 12, x + 13, t - 2] if not axis else [t - 12, x - 13, t - 2, x + 13]
            key = f"{u}-D{j}"
            q[u].append(
                dict(
                    z=str(z),
                    id=key,
                    slot=key,
                    b=box,
                    s=[key],
                    raw=str(z),
                    vec=[[axis, start, start + factor * z, t]],
                )
            )
    data = dict(
        doc="",
        groups=groups,
        q=q,
        x=q,
        technical=list(q),
        strong=[],
        tri=[],
        pairs=[dict(a="a", b="b", scope="x", chain=None)],
    )

    def matched():
        return pipeline.dimension_pairs(data, SimpleNamespace(native=True, pixels={}))[0]["a", "b"]

    assert len(matched()) == 3
    for i, item in enumerate(q["b"]):
        item["s"] = q["a"][i]["s"]
    assert not matched()


def test_ownership_does_not_join_the_two_targets_of_a_shared_plan():
    def link(source, target):
        return dict(
            scope="q",
            partition=False,
            dims=[],
            visual=False,
            struct=[],
            docs=[dict(method="indexed_call", label=target, source=source, target=target, refs=[target])],
        )

    rows = {("a", "p"): link("p", "a"), ("b", "p"): link("p", "b")}
    tech = set("abp")
    first = assembly.multiview(tech, dict.fromkeys(tech, "Product View"), rows, [], {})
    assert not first["links"]
    assigned, competing = assembly.allocate(
        tech, assembly.parts(tech, first["seeds"]), first["queue"], first["islands"]
    )
    assert not assigned and competing["p"] == [["a"], ["b"]]
    rows["a", "b"] = link("a", "b")
    joined = assembly.multiview(tech, dict.fromkeys(tech, "Product View"), rows, [], {})
    assigned, _ = assembly.allocate(
        tech, assembly.parts(tech, joined["seeds"]), joined["queue"], joined["islands"]
    )
    assert assigned["p"]["direct"] == ["a", "b"] and joined["links"] == [("a", "b")]


def test_half_page_partitions_keep_edge_runs_and_reject_dotted_separators():
    g = np.full((22, 120), 255, np.uint8)
    g[:11, 20] = 0
    g[11:, 21] = 0
    g[::2, 50] = 0
    assert structure.breaklines(g) == [[0, 21, 0, 22]]


def test_twin_review_precedes_group_expansion():
    tech = set("ab")
    dims = [
        dict(z=[str(z)] * 2, ids=[[f"a{i}"], [f"b{i}"]], s=[[f"A{i}"], [f"B{i}"]], why="registered")
        for i, z in enumerate((420, 1400))
    ]
    rows = {("a", "b"): dict(scope="q", docs=[], dims=dims, visual=True, struct=[], partition=False)}
    groups = {u: dict(p=1, box=[0, i, 700, i + 300]) for u, i in [("a", 0), ("b", 500)]}
    values = {
        u: [
            dict(
                z=str(z),
                id=f"{u}{i}",
                vec=[[i, 10, 500, 100]],
                b=[0, 10, 20, 20],
                raw=str(z),
                s=[u + str(i)],
            )
            for i, z in enumerate((420, 1400))
        ]
        for u in tech
    }
    first = assembly.multiview(tech, dict.fromkeys(tech, "Product View"), rows, [], {})
    assert first["links"] == [("a", "b")]
    graph = assembly.assemble_guarded((tech, rows, [], {}, groups, values, {}, True, first), None)
    assert not graph["links"] and graph["held_before_group"] == [("a", "b")] and graph["review"]


def test_relabeling_occurrences_cannot_establish_a_second_basis():
    catalog = {u: dict(page_number=1, role="Product View", representation_kind="unknown") for u in "ab"}
    inventory = [
        dict(
            group_id=u,
            occurrences=[
                dict(value_mm="1600", occurrence_id=u + "1"),
                dict(value_mm=str(n), occurrence_id=u + "2"),
            ],
        )
        for u, n in zip("ab", (390, 510))
    ]
    for combined in (False, True):
        msg = decision(
            "Q001",
            "a",
            "b",
            "same_item_combined" if combined else "same_item",
            witness_ids=["a1", "b1"],
            observation="The two widths are 1600 mm.",
            criterion="Dimensional Compatibility" if combined else "Structural Continuity",
        )
        payload = answer("ab", [msg])
        if combined:
            msg["other"].append(
                dict(
                    criterion="Geometric & Visual Compatibility",
                    observation="Both objects have the same width.",
                    witness_ids=["a1", "b1"],
                )
            )
        r = resolve(
            payload, pairs={"Q001": ("a", "b")}, catalog=catalog, notes=[], inventory=inventory, marks={}
        )
        assert not r.edges and r.coverage["errors"][0]["reason"] == "missing_or_invalid_evidence"


def test_directed_shared_source_observations_cannot_be_used_as_identity():
    catalog = {u: dict(page_number=1, role="Product View", representation_kind="unknown") for u in "abc"}
    local = SimpleNamespace(
        graph=dict(
            sources=[("a", "b", "addressed projection"), ("a", "c", "addressed projection")],
            common_layout=[],
            links=[],
        ),
        ownership={},
    )
    responses = [decision("Q001", "a", "b"), decision("Q002", "a", "c")]
    graph = resolve(
        answer("abc", responses),
        pairs=dict(Q001=("a", "b"), Q002=("a", "c")),
        catalog=catalog,
        notes=[],
        inventory=[],
        marks={},
        provisional=local,
    )
    assert not graph.edges
    assert sum(x["reason"] == "support_cannot_establish_identity" for x in graph.coverage["errors"]) == 2


def test_same_item_requires_a_cited_distinctive_local_pattern_or_a_separate_basis():
    catalog = {u: dict(page_number=1, role="Product View", representation_kind="unknown") for u in "ab"}
    inv = [
        dict(
            group_id=u,
            occurrences=[
                dict(value_mm=str(v), occurrence_id=f"{u}{j}") for j, v in enumerate((1490, 340, depth))
            ],
        )
        for u, depth in zip("ab", (400, 970))
    ]
    pair = ("a", "b")
    dims = [
        dict(z=[str(z)] * 2, s=[[f"left{j}"], [f"right{j}"]], ids=[[f"a{j}"], [f"b{j}"]])
        for j, z in enumerate((1490, 340))
    ]
    local = SimpleNamespace(graph=dict(links=[pair]), rows={pair: dict(dims=dims)}, ownership={})

    def check():
        msg = decision(
            "Q001",
            *pair,
            criterion="Dimensional Compatibility",
            observation="The total span and the asymmetric return register in both views.",
        )
        return resolve(
            answer("ab", [msg]),
            pairs=dict(Q001=pair),
            catalog=catalog,
            notes=[],
            inventory=inv,
            marks={},
            provisional=local,
        )

    result = check()
    assert result.coverage["complete"]
    assert set(result.edges[0]["evidence_facts"][0]["source_ids"]) == {"a", "b", "a0", "b0", "a1", "b1"}
    local.rows[pair]["dims"] = dims[:1]
    assert not check().edges
    local.rows[pair]["dims"] = dims
    local.graph["links"] = []
    assert not check().edges
    local.graph["links"] = [pair]
    dims[1]["s"][0] = dims[0]["s"][0]
    assert not check().edges


def test_horizontal_opening_retains_contact_order_coordinates_and_pixels():
    rng = np.random.default_rng(14)
    for height in (1, 2, 25, 36, 79, 130):
        for length in (3, 9, 27):
            image = (rng.random((height, 96)) < 0.13).astype("uint8")
            for row in (0, height // 2, height - 1):
                image[row : row + 2, :33] = 1
                image[row, 44:86] = 1
            for mask in (image, image.T.copy(), np.zeros_like(image)):
                opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, length), np.uint8))
                ref = cv2.connectedComponentsWithStats(opened, connectivity=8)[2][1:]
                actual = np.asarray(structure.horizontal_runs(mask, length)).reshape(-1, 5)
                np.testing.assert_array_equal(actual, ref)


@pytest.mark.parametrize("rotation,curve", [(0, False), (90, False), (180, True), (270, True)])
def test_page_reuses_path_packet_and_recovers_missing_curve_points(monkeypatch, rotation, curve):
    import pymupdf

    from agents.detection_dimension_chains import native_dimension_span_reader
    from agents.detection_vectors import read_vectors
    from agents.dimension_paths import Capture
    from agents.membership_evidence.pages import Pages

    with pymupdf.open() as pdf:
        page = pdf.new_page(width=160, height=110)
        page.draw_polyline([(10, 10), (90, 10), (50, 80), (10, 10)])
        if curve:
            page.draw_circle((50, 33), 6)
        else:
            page.draw_line((42, 34), (59, 22))
        page.set_rotation(rotation)
        contents = pdf.tobytes()
    with pymupdf.open(stream=contents, filetype="pdf") as pdf:
        page = pdf[0]
        capture = Capture(page)
        read_vectors(page, 1, 200, capture=capture)
        packet = capture.finish()
        spans = native_dimension_span_reader(contents, packets={1: packet})(1)
        assert spans.path_packet is packet[-1]
        assert any(kind == "triangle" for kind, _ in spans.symbols)
        dims = {
            1: {
                "fusion_dimensions": {
                    "width": int(page.rect.width),
                    "height": int(page.rect.height),
                }
            }
        }
        ref = Pages(dims, [], {}, [], True, pdf)
        expected = ref.projection(1, page, 1, set())
        ref.close()
        assert expected[0] and expected[0][0]["ink"]
        draws = []
        original = pymupdf.Page.get_cdrawings

        def observe(self, *args, **kwargs):
            draws.append(self.number)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(pymupdf.Page, "get_cdrawings", observe)
        obj = Pages(dims, [], {}, [], True, pdf, {1: (spans.path_packet, spans.symbols)})
        assert obj.projection(1, page, 1, set()) == expected
        assert draws == ([0] if curve else [])
        obj.close()


def test_calibrated_raster_is_only_requested_for_unresolved_corresponding_labels(
    monkeypatch,
):
    import pymupdf

    from agents.membership_evidence import pages

    with pymupdf.open() as pdf:
        pdf.new_page(width=72, height=72.08)
        frame = {1: {"fusion_dimensions": {"width": 200, "height": 201}}}
        groups = {
            "a": {"p": 1, "box": [0, 0, 90, 190]},
            "b": {"p": 1, "box": [100, 0, 190, 190]},
        }
        a = {"id": "A", "z": 20, "s": ["SF1"], "vec": [], "b": [15, 75, 29, 85]}
        b = {"id": "B", "z": 20, "s": ["SF2"], "vec": [], "b": [120, 75, 134, 85]}
        doc = {
            "doc": "",
            "groups": groups,
            "q": {"a": [a], "b": [b]},
            "x": {},
            "pairs": [{"a": "a", "b": "b"}],
        }
        image = np.full((201, 200), 255, "uint8")
        called = []
        render = pages.ruler_frame

        def record(page, size, gray):
            called.append(size)
            return render(page, size, gray)

        monkeypatch.setattr(pages, "ruler_frame", record)

        def compute_page():
            data = cv2.imencode(".png", image)[1].tobytes()
            book = pages.Pages(frame, [], {1: data}, [], True, pdf)
            book.prepare(doc, [], pdf)
            book.close()

        compute_page()
        assert called == [(200, 200)]
        called.clear()
        image[69, 1:180] = 0
        compute_page()
        assert not called
        image[:] = 255
        a["vec"] = b["vec"] = [(0, 1, 178, 69)]
        compute_page()
        assert not called


@pytest.mark.parametrize("same_page", [True, False])
def test_repeated_layout_protects_mixed_ruler_registration(same_page):
    from agents.membership_evidence.pages import ruler_requests

    def labels(prefix, offset):
        return [
            {
                "id": prefix + str(i),
                "z": value,
                "s": [prefix + str(i)],
                "b": [x + offset, y, x + offset + 20, y + 10],
                "vec": [(0, x, x + 20, y)],
            }
            for i, (x, y, value) in enumerate([(5, 30, "400"), (100, 45, "300"), (60, 90, "200")])
        ]

    left, right = labels("a", 0), labels("b", 50)
    data = {"a": left, "b": right}
    doc = {
        "groups": {"a": {"p": 1}, "b": {"p": 1 if same_page else 2}},
        "q": data if same_page else {},
        "x": {} if same_page else data,
        "pairs": [{"a": "a", "b": "b"}],
    }
    assert not ruler_requests(doc)[0]
    left[0]["vec"] = []
    assert ruler_requests(doc)[0] == {1}
    right[-1]["b"][1] += 20
    assert not ruler_requests(doc)[0]
    right[-1]["b"][1] -= 20
    right.append({**right[1], "id": "b3"})
    assert not ruler_requests(doc)[0]


def test_confirmed_support_has_direction_and_cannot_be_an_identity_or_an_orphan():
    catalog = {u: dict(page_number=1, role="Product View", representation_kind="plan_view") for u in "abc"}
    proposed = SimpleNamespace(
        graph=dict(links=[], sources=[("b", "a", "leader"), ("b", "c", "plan call")]), ownership={}
    )
    pairs = dict(Q001=("a", "b"), X1=("b", "c"))
    data = answer("b", [decision(t, *p, "confirm") for t, p in pairs.items()], solo="ac")
    data["solo"].sort(key=lambda row: row["group_id"])

    def run():
        return resolve(
            data, pairs=pairs, catalog=catalog, notes=[], inventory=[], marks={}, provisional=proposed
        )

    result = run()
    require_coverage(result)
    assert not result.edges and result.included == {"a", "c"}
    assert result.coverage["statuses"] == dict.fromkeys("abc", "Member")
    assert result.coverage["single_view_ids"] == ["a", "c"]
    assert {(z["source"], z["anchor"]) for z in result.links} == {("b", "a"), ("b", "c")}
    data["solo"][-1] = answer([], unrelated="c")["solo"][0]
    with pytest.raises(MembershipCoverageError, match="invalid_assignment"):
        require_coverage(run())
