"""Local Membership controls. Keep product boundaries independent of preliminary type."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from agents.detection_page_fusion import rectangle
from agents.membership16 import structure
from agents.membership16.staged import Assembly


def source(kind, box, page=2):
    return dict(representation_kind=kind, bbox=rectangle(box), page_number=page)


def reading(text, box, uid):
    return dict(text=text, fact_id=uid, page_number=2, bbox=rectangle(box), source="native_pdf_text")


def test_caption_outside_crop_needs_one_plan_two_positions_and_one_innermost_cut():
    catalog = {
        "p": source("side_elevation", (0, 0, 300, 100)),
        "wide": source("section", (0, 200, 300, 300)),
        "cut": source("front_elevation", (150, 200, 300, 300)),
    }
    cap = reading("Д-Д", (180, 310, 205, 320), "f")
    a = reading("Д", (10, 10, 18, 19), "left")
    b = reading("Д", (150, 10, 158, 19), "right")
    assert not structure.section_links(catalog, [cap, a, a], set(catalog))
    links = structure.section_links(catalog, [cap, a, b], set(catalog))
    assert links == [dict(plan="p", cut="cut", label="Д", refs=["f", "left", "right"])]
    assert not structure.section_links(catalog, [cap, a, dict(b, source="ocr")], set(catalog))
    other = reading("Д-Д", (45, 310, 70, 320), "second")
    assert not structure.section_links(catalog, [cap, a, b, other], set(catalog))
    catalog["another"] = source("section", (201, 220, 320, 290))
    assert not structure.section_links(catalog, [cap, a, b], set(catalog))


def test_complementary_spans_require_different_values_and_registered_sources():
    def span(mm):
        return dict(why="registered", z=[mm, mm], ids=[["p" + mm], ["s" + mm]])

    link = dict(label="P", refs=["caption", "one", "two"])
    a, b = span("734"), span("435")
    for weak in [a, dict(b, why="common"), dict(b, ids=[[], ["right"]]), dict(b, z=["435", "436"])]:
        assert not structure.complementary_proof(link, [a, weak])
    proof = structure.complementary_proof(link, [a, b])
    assert len(proof) == 2 and proof[0]["source_ids"] == link["refs"]
    assert set(proof[1]["source_ids"]) == {"p734", "s734", "p435", "s435"}


@pytest.mark.parametrize("role", ["unknown", "detail", "section", "specification_table"])
def test_nested_repeating_legend_has_no_product_unless_it_has_local_evidence(role):
    catalog = {
        "t": source("title_block", (0, 0, 50, 100)),
        "s": source(role, (5, 5, 45, 20)),
        "u": source("title_block", (0, 0, 50, 100), page=4),
    }
    rows = [dict(text=x, island_ids=["s", "t"]) for x in ["Glass", "Brass", "Steel", "Finishes"]]
    readings = {"t": rows, "s": rows, "u": deepcopy(rows)}
    def detect():
        return structure.nested_context(catalog, readings, {"t", "u"}, {"k18"})

    assert set(detect()) == {"s"}
    catalog["s"]["detail_parent"] = "parent"
    assert not detect()
    del catalog["s"]["detail_parent"]
    for extra in ("K18", "Veneer edge with thick capping"):
        readings["s"] = rows + [dict(text=extra, island_ids=["s", "t"])]
        assert not detect()
    readings["s"] = rows + [dict(text="outside", island_ids=["s"])]
    assert not detect()
    readings["s"] = rows
    catalog["s"]["bbox"] = rectangle((10, 10, 55, 30))
    assert not detect()


def layouts():
    a = Assembly.__new__(Assembly)
    a.reports = {}
    a.catalog = {
        "p": source("top_view", (10, 10, 30, 30)),
        "s": source("front_elevation", (10, 50, 30, 70)),
        "q": source("top_view", (60, 10, 80, 30)),
        "t": source("front_elevation", (60, 50, 80, 70)),
        "image": source("photograph", (20, 90, 80, 100)),
    }
    a.positions = {v: i for i, v in enumerate(a.catalog)}
    a.pages = {v: 2 for v in a.catalog}
    a.pages_meta = {2: {"stamp_match": {"text": "H47"}}, 4: {"stamp_match": {"text": "H48"}}}
    a.product_marks = {"h47", "h48"}
    a.ev = SimpleNamespace(readings=[dict(text="H47", page_number=2)])
    a.frames = {2: dict(fusion_dimensions={"width": 100})}
    a.headings = {2: [(14, "Variant C", "h1"), (64, "Variant D", "h2")]}
    a.limits = {"k"}
    a.measured = {"m": {}, "n": {}}
    a.idx = {"pairs": {"m": ["p", "s"], "n": ["q", "t"], "k": ["p", "q"]}}
    options = a.partitions(["p", "s", "q", "t"], record=False)
    assert options == [["p", "s"], ["q", "t"]]
    a.option_layouts = [options]
    proposals = [dict(views=p, options=[p], criteria=["M"], witnesses=["image"]) for p in options]
    return a, proposals


def test_only_explicit_alternatives_can_be_regrouped_without_mutating_input():
    a, proposals = layouts()
    before = deepcopy(proposals)
    product, = structure.regroup_options(a, proposals)
    assert proposals == before
    assert product["options"] == a.option_layouts[0]
    assert product["views"] == ["p", "s", "q", "t"] and product["witnesses"] == ["image"]
    assert a.reports["regrouped_options"][0]["proposals"] == before
    for headings in [[], [(10, "Variant A", "x")], [(10, "Zone A", "x"), (65, "Zone B", "y")]]:
        a.headings[2] = headings
        assert not a.partitions(product["views"])


@pytest.mark.parametrize("conflict", ["mark", "missing", "unrelated", "ordinary", "incomplete"])
def test_preserve_independent_products_despite_similar_projections(conflict):
    a, proposals = layouts()
    if conflict == "mark":
        a.ev.readings.append(dict(text="H48", page_number=2))
    elif conflict == "missing":
        a.pages_meta[2] = {}
    elif conflict == "unrelated":
        proposals[1]["witnesses"] = []
    elif conflict == "ordinary":
        proposals[1]["options"] = []
    else:
        proposals[1]["views"] = ["q"]
    assert structure.regroup_options(a, proposals) == proposals and not a.reports


@pytest.mark.parametrize("reason", ["shared", "partial", "foreign", "single", "written", "unresolved", "ordinary"])
def test_verified_shared_image_can_arrive_after_technical_proposals(reason):
    from agents.membership16.verification import _late_options
    a, proposals = layouts()
    a.groups = {i: dict(g, options=[], witnesses=[]) for i, g in zip(["I03", "I08"], proposals)}
    a.owner = {v: i for i, g in a.groups.items() for v in g["views"]}
    a.unresolved = set(a.owner)
    a.admin = set()
    a.fixed = {"note": dict(kind="shared", owners=["I03", "I08"])}
    a.reports["single_option_claims"] = [g["views"] for g in proposals]
    use = dict(source="image", kind="evidence", owners=["I03", "I08"])
    a.assignments = [use]
    issues = []
    if reason == "partial":
        use["region"] = [10, 20, 490, 610]
    if reason == "foreign":
        a.ev.readings.append(dict(text="H48", page_number=2))
    if reason == "single":
        use["owners"].pop()
    if reason == "written":
        use["kind"] = "shared"
    if reason == "unresolved":
        issues.append(dict(affected_ids=["image"]))
    if reason == "ordinary":
        a.reports["single_option_claims"].pop()
    remap, resolved = _late_options(a, issues)
    if reason == "shared":
        assert remap == {"I08": "I03"} and resolved == {frozenset(g["views"]) for g in proposals}
        assert a.groups["I03"]["options"] == a.option_layouts[0] and set(a.groups) == {"I03"}
        assert use["owners"] == ["I03"] and a.fixed["note"] == dict(kind="item", owners=["I03"])
        assert not a.unresolved and set(a.owner.values()) == {"I03"}
    else:
        assert not remap and not resolved and len(a.groups) == 2 and len(a.unresolved) == 4
