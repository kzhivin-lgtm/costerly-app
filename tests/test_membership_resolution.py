"""Membership 15.2. Synthetic, provenance-preserving cases without private files or providers."""

from collections import defaultdict
from copy import deepcopy
from types import SimpleNamespace

import pytest
from test_detection15 import answer, decision

from agents.membership_decisions import (
    MembershipCoverageError,
    require_coverage,
    resolve,
)
from agents.membership_evidence.assembly import parts
from agents.membership_evidence.ownership import Claim, decisions, require_scope
from agents.membership_evidence.solo import classify, third
from agents.membership_evidence.structure import edge
from agents.membership_routing import route


def planned(c):
    return route(c["pairs"], c["catalog"], c["inventory"], c["provisional"])


def case(joins=(), arms=(), banned=(), support=(), held=(), review=(), twins=(), loc=(), sections=()):
    rows = {}
    inv = defaultdict(dict)
    links = set()
    known = set()

    def obs(p):
        known.update(p)
        return rows.setdefault(
            p, dict(dims=[], struct=[], visual=False, docs=[], partition=False, scope="q", details=[])
        )

    for x, y in joins:
        p = edge(x, y)
        obs(p)["struct"] = [["bearing", x]]
        links.add(p)
    for x, y, z, src in arms:
        p = edge(x, y)
        row = obs(p)
        links.add(p)
        ids = [[u + ":" + str(z)] for u in p]
        for u, i in zip(p, ids):
            inv[u][i[0]] = z
        ids0 = [[src] if u == x else [u + ":" + src] for u in p]
        row["dims"].append(dict(why="registered", ids=ids, s=ids0, z=[str(z), str(z)]))
    for x, y in support:
        obs(edge(x, y))
    for x, y in banned:
        obs(edge(x, y))["partition"] = True
    for x, y in twins:
        p = edge(x, y)
        r = obs(p)
        r["visual"] = True
        r["details"] = ["outline"]
    graph = dict(
        links=sorted(links),
        sources=[(u, v, "addressed projection") for u, v in support],
        held_before_group=[edge(*p) for p in held],
        review=[(*edge(*p), "identity ambiguous") for p in review],
        common_layout=[],
        corroboration=[],
        localization=[],
        opposed_profiles=[edge(*p) for p in loc],
    )
    cat = {
        k: dict(
            group_id=k,
            role="Product View",
            page_number=1,
            representation_kind="section" if k in sections else "front_elevation",
        )
        for k in sorted(known)
    }
    inventory = [
        dict(group_id=u, occurrences=[dict(occurrence_id=t, value_mm=z) for t, z in inv[u].items()])
        for u in cat
    ]
    ev = SimpleNamespace(
        doc=dict(tri=[], groups={}, q={}),
        readings=[],
        item_fields={},
        outside={},
        rows=rows,
        graph=graph,
        ownership={},
        details={p: r["details"] for p, r in rows.items()},
    )
    return dict(
        catalog=cat,
        inventory=inventory,
        marks={},
        notes=[],
        pairs={f"Q{i:03}": p for i, p in enumerate(sorted(rows), 1)},
        provisional=ev,
    )


def test_fixed_components_one_hop_and_no_bridges():
    def check(name, c, initial, expanded=(), src=()):
        plan = planned(c)
        assert plan.core == {edge(*z) for z in initial}, name
        assert plan.added == {edge(*z) for z in expanded}, name
        assert plan.sources == set(src), name
        assert len(plan.waiting) + len(plan.handled) == len(plan.pair_map), name

    ab = [("a", "b")]
    ac = [("c", "a", 75, "c-1")]
    bc = [("c", "b", 120, "c-2")]
    arms = ac + bc
    cd = [("c", "d")]
    cb = [("b", "c")]
    two = ab + [("d", "e")]
    ab0 = case(ab, arms)
    check("two distinct arms", ab0, ab, ac0 := [("a", "c"), ("b", "c")])
    check("one arm", case(ab, ac), ab)
    check("same size", case(ab, ac + [("c", "b", 75, "c-2")]), ab)
    check("one reading in two chains", case(ab, ac + [("c", "b", 120, "c-1")]), ab)
    check("same target twice", case(ab, ac + [("c", "a", 120, "c-2")]), ab)
    check("no initial group", case([], arms), [])
    check("opposed partition", case(ab, arms, banned=[("a", "c")]), ab)
    check("partition on third member", case(ab + [("b", "f")], arms, banned=[("c", "f")]), ab + [("b", "f")])
    check("cross-group bridge", case(two, [("a", "d", 1, "l"), ("b", "e", 2, "r")]), two)
    check("two competing groups", case(two, arms + [("c", "d", 2, "l"), ("c", "e", 3, "r")]), two)
    check("one competing arm", case(two, arms + [("c", "d", 2, "l")]), two)
    check("no chaining via c", case(ab, arms + [("d", "a", 23, "l"), ("d", "c", 24, "r")]), ab, ac0)
    check(
        "two admissions conflict", case(ab, arms + [("d", "a", 23, "l"), ("d", "b", 24, "r")], banned=cd), ab
    )
    check("review stays open", case(ab, arms, review=[("b", "c")]), ab)
    check("conflicting seed path", case(ab + cb, banned=[("a", "c")]), [])
    check("section-only group", case(ab, sections=("a", "b")), [])
    check("structure permits a section", case(ab, sections=["a"]), ab)
    check(
        "protected shared source",
        case(ab, arms, support=[("c", "a"), ("c", "b")]),
        ab,
        src=[("c", "a"), ("c", "b")],
    )
    check(
        "one plan, two owners", case(two, support=[("c", "a"), ("c", "e")]), two, src=[("c", "a"), ("c", "e")]
    )
    check("orphan attachment", case(support=[("c", "a")]), [])
    check("ambiguous source direction", case(ab, support=[("c", "a"), ("a", "c")]), [])
    check("identical profiles", case([], ac, twins=[("c", "a")]), [])
    check("held lookalikes", case([], ac, twins=[("c", "a")], held=[("c", "a")]), [])
    check("distinguishable profiles", case([], ac, twins=[("c", "a")], loc=[("c", "a")]), [("a", "c")])
    check(
        "renamed, reversed IDs",
        case([("z", "y")], [("a", "z", 105, "L"), ("a", "y", 240, "R")]),
        [("z", "y")],
        [("a", "z"), ("a", "y")],
    )


def test_closed_proofs_do_not_need_a_provider_row_and_still_count_toward_coverage():
    c = case([("a", "b")], [("c", "a", 75, "u"), ("c", "b", 90, "v")], support=[("d", "a")])
    plan = planned(c)
    assert not plan.waiting and plan.members == set("abcd")
    data = answer([])
    m = resolve(data, **c, routing=plan)
    require_coverage(m)
    assert m.coverage["complete"] and m.coverage["answered_pairs"] == 4
    assert m.included == set("abc") and m.coverage["statuses"] == dict.fromkeys("abcd", "Member")
    extra = dict(source="d", anchor="a", mark="", witness="Additional reference to the same owner.")
    data["source_ownership"]["source_links"] = [extra]
    before = deepcopy(data)
    m = resolve(data, **c, routing=plan)
    require_coverage(m)
    assert data == before and len(m.links) == 1 and extra["witness"] in m.links[0]["witness"]
    for failure in [
        answer(["a"]),
        answer([], [decision("Q001", "a", "b")]),
        answer([], links=[extra, extra]),
        answer([], links=[dict(extra, source="a", anchor="d")]),
    ]:
        with pytest.raises(MembershipCoverageError):
            require_coverage(resolve(failure, **c, routing=plan))


def test_open_pair_can_never_silently_override_fixed_identity_or_be_skipped():
    c = case([("a", "b"), ("b", "c")], banned=[("a", "z")])
    c["provisional"].rows["a", "c"] = dict(
        struct=[], dims=[], docs=[], visual=False, partition=False, scope="q"
    )
    c["pairs"]["Q004"] = ("a", "c")
    plan = planned(c)
    assert plan.members == set("abc")
    for verdict in ("incompatible", None):
        rows = [decision(k, *c["pairs"][k], "insufficient_evidence") for k in plan.waiting if k != "Q004"]
        if verdict:
            rows.append(decision("Q004", "a", "c", verdict))
        with pytest.raises(MembershipCoverageError):
            require_coverage(resolve(answer([], rows, solo="z"), **c, routing=plan))


def vrow(id, kind, role):
    return dict(group_id=id, representation_kind=kind, role=role, page_number=1)


def dims(key, seq):
    return [
        dict(id=f"{key}-o{i}", z=str(z), s=[f"{key}-s{i}"], vec=[[a, l, h, 0]])
        for i, (z, a, l, h) in enumerate(seq)
    ]


def scene(
    *,
    kind="section",
    box=(690, 230, 780, 410),
    width=1200,
    child=False,
    other=False,
    external=False,
    tri=True,
    reverse=False,
    turn=False,
    scale=1,
    shift=0,
    conflict=False,
    partition=False,
    cover="front_elevation",
    vectors=True,
    alias=False,
    no_split=False,
    reordered=False,
    one=False,
    secondary=False,
    info=False,
):
    catalog = {
        "V": vrow("V", cover, "Product View"),
        "W": vrow("W", kind, "Supporting Evidence"),
        "P": vrow("P", "floor_plan", "Document Context"),
    }
    if child:
        catalog["W"]["detail_parent"] = "V"
    if conflict:
        catalog["W"]["detail_parent"] = "P"
    groups = {"V": dict(box=[200, 140, 600, 480]), "W": dict(box=list(box)), "P": dict(box=[210, 0, 590, 90])}
    rows = {}
    techset = {"V"}
    pos = [(1200, 0, 30, 270), (1860, 1, 17, 389), (350, 0, 30, 100)]
    if no_split:
        pos = pos[:2]
    arm = [(width, 0, 0, 240), (350, 0, shift, 70 + shift)][: 1 if one else 2]
    if reverse:
        arm = [(z, a, 240 - y, 240 - x) for z, a, x, y in arm]
    arm = [(z, 1 - a if turn else a, x * scale + 800, y * scale + 800) for z, a, x, y in arm]
    q = {"V": dims("V", pos), "W": dims("W", arm)}
    if alias:
        q["W"][1]["s"] = q["W"][0]["s"]
    if not vectors:
        for rr in q.values():
            for item in rr:
                item["vec"] = []
    if other:
        catalog["Y"] = vrow("Y", "side_elevation", "Product View")
        techset.add("Y")
        groups["Y"] = dict(box=[870, 140, 1270, 480])
        q["Y"] = dims("Y", pos)
    if external:
        catalog["X"] = dict(vrow("X", "rear_elevation", "Product View"), page_number=2)
        techset.add("X")
        groups["X"] = dict(box=[220, 135, 580, 395])
        rows["V", "X"] = dict(scope="x", partition=False, docs=[], dims=[{}], struct=[])
    if partition:
        rows["V", "W"] = dict(scope="q", partition=True, docs=[], dims=[], struct=[])
    if secondary:
        catalog["W"]["page_number"] = 2
    graph = dict(review=[], common_layout=[], held_before_group=[], localization=[])
    if reordered:
        catalog = dict(reversed(list(catalog.items())))
    packet = dict(
        outside=[
            dict(evidence=[dict(source="P", target="V", label="a", method="scoped_pointer", refs=["i", "j"])])
        ]
        if info
        else []
    )
    data = dict(catalog=catalog, provisional=SimpleNamespace(rows=rows, graph=graph))
    doc = dict(q=q, groups=groups, tri=[["V", "W", "P"]] if tri else [])
    ev = data["provisional"]
    ev.doc = doc
    ev.graph.update(links=[], sources=[], opposed_profiles=[])
    ev.outside = {("P", "V"): packet["outside"][0]["evidence"]} if info else {}
    ev.ownership = {}
    ev.readings = []
    ev.item_fields = {}
    return data, techset


S = True
R = False


@pytest.mark.parametrize(
    "name,expected,values",
    [
        ("local section", S, {}),
        ("diagonal adjacent section", S, dict(box=(660, 570, 870, 710))),
        ("rotated by 90 degrees", S, dict(turn=True)),
        ("mirror with reversed order", S, dict(reverse=True)),
        ("rescaled support", S, dict(scale=0.6)),
        ("reordered inventory", S, dict(reordered=True)),
        ("recorded detail parent", S, dict(kind="detail", child=True, tri=False)),
        ("local detail in projection set", S, dict(kind="detail_view")),
        ("plan projection without a nearby cut", S, dict(info=True, box=(1800, 200, 2020, 380))),
        ("far section alone", R, dict(box=(2000, 230, 2100, 410))),
        ("overlaid note", R, dict(box=(260, 230, 420, 410))),
        ("different page", R, dict(secondary=True, tri=False)),
        ("one common span", R, dict(one=True)),
        ("unsupported drawing scope", R, dict(tri=False)),
        ("partial drawing", R, dict(no_split=True)),
        ("two owners at equal distances", R, dict(other=True)),
        ("other owner closer", R, dict(other=True, box=(775, 230, 860, 410))),
        ("incompatible length", R, dict(width=880)),
        ("same lengths wrong division", R, dict(shift=28)),
        ("detail of a different parent", R, dict(conflict=True, kind="detail")),
        ("cross-sheet competitor", R, dict(external=True)),
        ("section cannot start the item", R, dict(cover="section")),
        ("unknown title-only context", R, dict(vectors=False, cover="unknown")),
        ("top alone", R, dict(cover="top_view")),
        ("two copies of the same OCR", R, dict(alias=True)),
        ("barrier", R, dict(partition=True)),
        ("no vectors", R, dict(vectors=False)),
        ("adjacent room plan", R, dict(kind="floor_plan")),
        ("render alone is not a section", R, dict(kind="render")),
        ("unaddressed loose detail", R, dict(tri=False, kind="detail")),
    ],
    ids=lambda x: x if isinstance(x, str) else None,
)
def test_neighbor_needs_physical_measurements_and_confirmed_scope(name, expected, values):
    c, technical = scene(**values)
    result = classify(c["provisional"], c["catalog"], technical, set(), set(), {"V"}, set())
    assert result["V"]["solo"] is expected, name


def test_status_and_owner_are_checked_together_without_filling_omitted_actions():
    c, _ = scene()
    c.update(inventory=[], pairs={}, marks={}, notes=[])
    plan = planned(c)
    data = answer([], unrelated="VWP")
    m = resolve(data, **c, routing=plan)
    require_coverage(m)
    assert m.coverage["statuses"] == dict(V="Standalone", W="Member", P="Unrelated")
    assert [(x["source"], x["anchor"]) for x in m.links] == [("W", "V")]
    claim = Claim(**m.coverage["local_resolution"]["claims"][0])
    assert len(claim.refs) == 4
    with pytest.raises(MembershipCoverageError, match="Unaccounted"):
        require_scope([claim], parts(m.included, []), {}, m.coverage["statuses"], [], set())
    data["island_actions"].pop()
    with pytest.raises(MembershipCoverageError, match="missing_island"):
        require_coverage(resolve(data, **c, routing=plan))


def test_positive_exclusion_is_distinct_from_failure_to_establish_a_complete_item():
    c, _ = scene(vectors=False)
    c.update(inventory=[], pairs={}, marks={}, notes=[])
    plan = planned(c)
    data = answer([], unrelated="VWP")
    m = resolve(data, **c, routing=plan)
    assert m.coverage["pending_ids"] == ["V"] and "V" not in m.coverage["statuses"]
    data["island_actions"][0]["alternatives_excluded"] = (
        "The publisher identifies this as an example outside the supplied scope."
    )
    m = resolve(data, **c, routing=plan)
    require_coverage(m)
    assert m.coverage["complete"] and m.coverage["statuses"]["V"] == "Unrelated"


def triangle(mode):
    names = ["p", "u", "v", "x", "y"]
    cat = {u: vrow(u, "unknown", "Product View") for u in names}
    g = parts(names, [("u", "v"), ("x", "y")] if mode != "two owners" else [("u", "x"), ("v", "y")])
    if mode == "no owner":
        g = parts(names, [])
    tri = [["p", "u", "v"]]
    if mode == "no triple":
        tri = []
    if mode == "two triples":
        tri.append(["p", "x", "y"])
    if mode == "same triple twice":
        tri.append(["v", "p", "u"])
    q = {
        "p": dims("p", [(1800, 0, 0, 450), (720, 1, 0, 180)]),
        "u": dims("u", [(1800, 0, 40, 400), (1930, 1, 20, 406)]),
        "v": dims("v", [(720, 0, 70, 214), (1930, 1, 35, 421)]),
    }
    if mode == "scaled and rotated":
        for rec in q["p"]:
            a, l, h, d = rec["vec"][0]
            rec["vec"] = [[1 - a, 800 - 2 * l, 800 - 2 * h, d]]
    if mode == "same fact":
        q["p"][0]["s"] = q["p"][1]["s"]
    if mode == "shared OCR":
        q["u"][0]["s"] = q["p"][0]["s"]
    if mode == "only one axis":
        q["p"].pop()
    if mode == "only one match":
        q["v"][0]["z"] = "470"
    if mode == "repeated width":
        q["p"][1]["z"] = q["v"][0]["z"] = "1800"
    if mode == "no paths":
        for r in q["p"]:
            r["vec"] = []
    if mode in ("total confirmed by chain", "gap in chain", "unsubstantiated total", "shared chain reading"):
        q["v"][0]["vec"] = []
        if mode != "unsubstantiated total":
            q["v"] += dims(
                "chain", [(450, 0, 70, 160), (270, 0, 160 if mode != "gap in chain" else 175, 214)]
            )
        if mode == "shared chain reading":
            q["v"][-1]["s"] = q["v"][0]["s"]
    if mode in ("one axis plus end", "end missing", "interior mismatch", "total without end", "end borrowed"):
        q = {
            "p": dims("p", [(2000, 0, 0, 200), (480, 0, 152, 200)]),
            "u": dims("u", [(2000, 1, 0, 400), (480, 1, 304, 400)]),
            "v": dims("v", [(1520, 0, 0, 76), (480, 0, 76, 100)]),
        }
        if mode == "end missing":
            q["v"].pop()
        if mode == "interior mismatch":
            q["u"][1]["vec"] = [[1, 112, 208, 0]]
        if mode == "total without end":
            q["p"].pop()
        if mode == "end borrowed":
            q["v"][1]["s"] = q["u"][1]["s"]
    available = {edge("p", "v"), edge("p", "u")}
    if mode == "matching other group":
        available |= {edge("p", "x"), edge("p", "y")}
        q["x"] = dims("x", [(1800, 0, 0, 900)])
        q["y"] = dims("y", [(720, 0, 0, 360)])
    if mode == "missing pair":
        available.pop()
    if mode == "detail":
        cat["p"]["representation_kind"] = "section"
    if mode == "another parent":
        cat["p"]["detail_parent"] = "x"
    if mode == "other sheet":
        cat["v"]["page_number"] = 5
    banned = {edge("p", "u")} if mode == "divider" else {edge("u", "v")} if mode == "split group" else set()
    claims = {("p", "x")} if mode == "outside owner" else {("y", "p")} if mode == "other reference" else set()
    return third("p", tri, g, set(names), cat, available, banned, claims, dict(q=q))


@pytest.mark.parametrize(
    "case,expected",
    [
        (v, i < 5)
        for i, v in enumerate(
            [
                "independent axes",
                "scaled and rotated",
                "same triple twice",
                "total confirmed by chain",
                "one axis plus end",
                "two owners",
                "no owner",
                "two triples",
                "no triple",
                "same fact",
                "shared OCR",
                "only one axis",
                "only one match",
                "repeated width",
                "no paths",
                "gap in chain",
                "unsubstantiated total",
                "shared chain reading",
                "end missing",
                "interior mismatch",
                "total without end",
                "end borrowed",
                "matching other group",
                "missing pair",
                "detail",
                "another parent",
                "other sheet",
                "divider",
                "split group",
                "outside owner",
                "other reference",
            ]
        )
    ],
)
def test_third_projection_can_support_only_one_already_established_item(case, expected):
    assert bool(triangle(case)) == expected


def test_ownership_preserves_local_proof_and_existing_owners():
    g = parts({"U", "V", "T", "K"}, [("U", "V")])

    def doc(a="U", label="1", s="S", origin="addressed call"):
        return Claim(s, a, origin, label, ("x", "y"), "label " + label)

    def observe(
        name,
        claims,
        want=(),
        review=(),
        prior=(),
        queue=(),
        reject=(),
        blocked=(),
        admin=(),
        dispute=(),
        parent=None,
    ):
        states = dict(
            U="Member",
            V="Member",
            T="Standalone",
            K="Standalone",
            S="Member" if prior else "Unrelated",
            P="Unrelated",
            L="Unrelated",
        )
        chosen, held = decisions(
            claims,
            g,
            states,
            {edge(*p) for p in queue},
            {(s, g[a]) for s, a in prior},
            {"W"},
            set(blocked),
            set(reject),
            set(admin),
            parent or {},
            set(dispute),
        )
        ok = set(chosen) == {(s, g[a]) for s, a in want} and {s for s, _ in held} == set(review)
        assert ok, name

    one = [("S", "U")]
    observe("directly addressed use", [doc()], one)
    observe("verified solo witness", [doc("T", origin="solo call")], [("S", "T")])
    observe("two views within a single component", [doc(), doc("V", "2")], one)
    observe("duplicate OCR reference", [doc(), doc()], one)
    observe("two clearly addressed owners", [doc(), doc("T", "2")], [*one, ("S", "T")])
    observe("same label competing", [doc(), doc("T")], review=["S"])
    observe("prior use at a different anchor", [doc()], prior=[("S", "V")])
    observe("extra established use", [doc("T", "2")], [("S", "T")], prior=one)
    observe("prior ownership with disputed additional target", [doc("W", "2")], review=["S"], prior=one)
    observe("technical member cannot bridge", [doc("T", "1", "U")], review=["U"])
    observe("internal technical corroboration", [doc("V", "1", "U")])
    observe("ambiguous grounding", [doc(origin="check scope")], review=["S"])
    observe("true explicit negative with contrary source", [doc()], review=["S"], reject=["S"])
    observe("explicit negative without proof", [], reject=["S"])
    observe("title alone", [doc()], admin=["S"])
    observe("generic page context", [doc(origin="context")])
    observe("section nearby without registration", [doc(origin="proximity")])
    observe("structural witness without use", [doc(origin="structural witness")])
    observe("target has no established owner", [doc("P")], review=["S"])
    observe("pending source cannot be automatically reclassified", [doc(s="W")], review=["W"])
    observe("pending owner", [doc("W")], review=["S"])
    observe("role dispute", [doc()], review=["S"], dispute=["S"])
    observe("issued direct comparison", [doc()], review=["S"], queue=one)
    observe("issued comparison on another anchor", [doc()], review=["S"], queue=[("S", "V")])
    observe("issued assignment already confirmed", [doc()], queue=one, prior=one)
    observe("hard partition", [doc()], review=["S"], blocked=[edge("S", "U")])
    observe("true parent", [doc()], one, parent={"S": "V"})
    observe("rival parent", [doc()], review=["S"], parent={"S": "T"})
    observe(
        "one source has two competing geometric owners",
        [doc(label="", origin="interval"), doc("T", "", origin="interval")],
        review=["S"],
    )
    observe("same owner corroborated by two different sources", [doc(), doc(s="L")], [*one, ("L", "V")])
    observe("disputed scope cannot cancel another supported use", [doc(), doc("W", "2")], one, review=["S"])
    observe("independent weak claims cannot chain", [doc(), doc("S", "2", "P")], one, review=["P"])
    for name, x, ad in [
        ("unknown source", doc(s="not-issued"), []),
        ("unknown target", doc("not-issued"), []),
        ("self reference", doc("S"), []),
        ("invalid administrative proof", doc(origin="solo call"), ["S"]),
        ("missing provenance", Claim("S", "U", "interval"), []),
    ]:
        with pytest.raises(MembershipCoverageError):
            observe(name, [x], admin=ad)


def test_contradictory_exclusion_goes_to_review_without_overriding_confirmed_items():
    c, _ = scene()
    c.update(inventory=[], pairs={}, marks={}, notes=[])
    data = answer([], unrelated="VWP")
    data["island_actions"][0]["alternatives_excluded"] = "The caption places this outside the supplied scope."
    m = resolve(data, **c, routing=planned(c))
    assert m.coverage["pending_ids"] == ["V"]
    assert "V" not in m.included and "V" not in m.coverage["statuses"]
