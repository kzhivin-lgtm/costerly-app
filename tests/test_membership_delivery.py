"""Verify the issued request and the ordered response separately. No live inference."""

from copy import deepcopy
from functools import partial
import hashlib
import json
from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest
from test_detection15 import answer
from test_membership_resolution import planned, scene, vrow

from agents import anthropic_adapter as adapter, membership_input
from agents.detection_page_fusion import rectangle
from agents.membership_decisions import (
    MembershipCoverageError,
    require_coverage,
    resolve,
)
from agents.membership_delivery import Delivery, dim_ok, prepare_delivery
from agents.membership_input import fingerprint_lines
from agents.membership_ocr import format_island_ocr, index_readings
from agents.membership_titles import convert_stamp


def reading(fid, text, group="T", kind="text"):
    return dict(
        fact_id=fid,
        text=text,
        page_number=1,
        bbox=rectangle((10, 10, 70, 30)),
        island_ids=[group],
        annotation_ids=[],
        ocr_kind=kind,
    )


def test_local_stamp_keeps_mixed_technical_text_and_conflicts():
    rows = [
        reading(str(i), x) for i, x in enumerate(["Date", "Client", "Item number: 07", "Sheet number: 12"])
    ]
    rows.append(reading("x", "H=60", kind="dimensions"))
    fields, omit = convert_stamp(rows, "12")
    assert fields == {"item_number": "07", "sheet_number": "12"}
    assert "x" not in omit
    assert convert_stamp(rows[:1], None) is None
    assert convert_stamp(rows, "13") is None
    assert convert_stamp(rows + [reading("b", "Item number: 08")], "12") is None


@pytest.mark.parametrize(
    "extra",
    [
        dict(approximate=True),
        dict(disputed=True),
        dict(conflict=True),
        dict(ambiguous=True),
    ],
)
def test_only_exact_measurements_can_replace_printed_values(extra):
    row = reading("a", "60", "V", "dimensions")
    index_readings([row])
    occurrence = dict(value_mm="600", unit_basis="cm", original_text="60")
    assert dim_ok(row, [("V", occurrence)], "cm")
    assert not dim_ok(row, [("V", dict(occurrence, **extra))], "cm")
    assert not dim_ok(dict(row, dimension_chain=["a", "b"]), [("V", occurrence)], "cm")
    assert not dim_ok(row, [("W", occurrence)], "cm")
    assert not dim_ok(row, [("V", occurrence)] * 2, "cm")
    assert not dim_ok(row, [("V", occurrence)], "mm")


def test_shared_positions_require_all_aliases_and_keep_source_indices():
    rows = [reading("a", "60"), reading("b", "60"), reading("c", "61")]
    shown = set()
    text = format_island_ocr(rows, [], shown, omit={"a"})
    assert text.count('"60"') == 1 and shown == {"a", "b", "c"}
    shown = set()
    text = format_island_ocr(rows, [], shown, omit={"a", "b"})
    assert '"60"' not in text and shown == {"c"}
    assert rows[2]["ocr_position"] == dict(scope="T", index=1, request_index=0)


def test_occurrences_are_scoped_only_on_the_wire():
    o = dict(occurrence_id="A-D009", value_mm="600", source_fact_ids=[])
    view = dict(group_id="A", occurrences=[o])

    def packet():
        return list(fingerprint_lines([view], {"values": []}, "mm", [], {}))[-1]

    assert '"D009"' in packet() and o["occurrence_id"] == "A-D009"
    view["occurrences"].append(o)
    with pytest.raises(ValueError):
        packet()
    view["occurrences"] = [dict(o, occurrence_id="B-D009")]
    with pytest.raises(ValueError):
        packet()


@pytest.mark.parametrize(
    "retain",
    [
        "closed",
        "missing overview",
        "projection",
        "owner",
        "note",
        "parent",
        "witness",
        "shared OCR",
    ],
)
def test_fixed_views_are_still_available_for_open_tasks(retain):
    cat = {u: vrow(u, "front_elevation", "Product View") for u in "ABCD"}
    cat["A"]["page_number"] = 2
    cat["D"]["page_number"] = 3
    pair = ("B", "C")
    ev = NS(rows={pair: {}}, graph={}, details={}, outside={}, ownership={}, item_fields={})
    routing = NS(members={"A", "B"}, support={}, sources=set(), local={("A", "B")})
    if retain == "parent":
        cat["C"]["detail_parent"] = "A"
    if retain == "owner":
        ev.ownership["C"] = [{"anchor": "A"}]
    rows = [dict(reading("t", "value"), island_ids=["A", "C"])] if retain == "shared OCR" else []
    plan, _, _, _ = prepare_delivery(
        cat=cat,
        notes=[dict(annotation_id="x", page_number=2)] if retain == "note" else [],
        indexed=index_readings(rows),
        inventory=[],
        unit="mm",
        context={"pages": []},
        ev=ev,
        routing=routing,
        open_pairs={"Q001": pair},
        queue=NS(pairs={pair: {}}),
        observations={"Q001": {"witness_ids": ["A"]} if retain == "witness" else {}},
        overview={1, 3} if retain == "missing overview" else {1, 2, 3},
        references=[],
        projections=[dict(views=["A", "D"])] if retain == "projection" else [],
        adjacent={},
        marks={},
    )
    assert plan.solo == {"C", "D"}
    assert plan.full == (set("BCD") if retain == "closed" else set("ABCD"))


def test_source_ledger_is_required_even_for_assigned_sources():
    c, _ = scene()
    c.update(inventory=[], pairs={}, marks={}, notes=[])
    r = planned(c)
    r.delivery = Delivery(frozenset("V"), frozenset("WP"), frozenset(), frozenset("VWP"))
    owner = dict(source="W", anchor="V", mark="", witness="Callout on the elevation.")
    payload = answer("W", solo="V", unrelated="P", links=[owner], sources="WP")
    result = resolve(payload, **c, routing=r)
    require_coverage(result)
    assert result.coverage["statuses"] == {"V": "Member", "W": "Member", "P": "Unrelated"}
    assert result.coverage["single_view_ids"] == ["V"]
    source_rows = payload["sources"]
    for wrong in [
        source_rows[:1],
        source_rows[1:],
        source_rows * 2,
        source_rows[::-1],
        [dict(source_rows[0], finding=" "), source_rows[1]],
        [*source_rows, dict(source_rows[1], group_id="V")],
    ]:
        with pytest.raises(MembershipCoverageError):
            require_coverage(resolve(dict(payload, sources=wrong), **c, routing=r))
    with pytest.raises(MembershipCoverageError, match="missing_island"):
        require_coverage(resolve(dict(payload, solo=[]), **c, routing=r))


@pytest.fixture(params=["15.4 control", "16.0"])
def joint_request(request):
    from agents.membership16.contract import build, provider_schema
    from agents.membership16.request import alias

    current = request.param == "16.0"
    groups = [
        dict(group_id=f"sheet-1-view-{i}", page_number=1, representation_kind=kind, role=role)
        for i, (kind, role) in enumerate(
            [
                ("front_elevation", "Product View"),
                ("render", "Supporting Evidence"),
                ("photograph", "Supporting Evidence"),
                ("title_block", "Document Context"),
            ],
            1,
        )
    ]
    groups.extend(
        dict(group_id=f"sheet-2-view-{i}", page_number=2, representation_kind="top_view", role="Product View")
        for i in (1, 2)
    )
    catalog = {g["group_id"]: g for g in groups}
    view, render, photo, stamp, fixed, hidden = catalog
    plan = Delivery(
        frozenset([view]), frozenset([render, photo]), frozenset([stamp]), frozenset(catalog) - {hidden}
    )
    crops = [dict(group_id=u, page_number=g["page_number"], bytes=u.encode()) for u, g in catalog.items()]
    pages = [dict(page_number=n, bytes=f"page {n}".encode()) for n in (1, 2)]
    labeled = adapter.membership_image_inventory(
        crops, groups, {view, render, photo, fixed, hidden}, joint_membership=True
    )
    packet = None
    evidence = "OCR | ספה\nFingerprint\nQ001"
    if current:
        aliases = {uid: alias(uid) for uid in catalog}
        packet = NS(aliases=aliases,index=dict(islands=list(aliases.values()),notes=[],pairs={"Q001":["1.1","1.2"]}))
        labeled = [dict(row,group_id=aliases[row["group_id"]]) for row in labeled]
        evidence = 'OCR | ספה\nFingerprint\n["Q001","1.1","1.2"]'
    else:
        labeled = [row for row in labeled if row["group_id"] in plan.full]
    content = adapter.build_detection_v5_membership_content_blocks(
        view_crops=labeled, page_context_images=pages, user_text=evidence, joint_membership=True
    )
    audit = dict(
        summarized_ids=[] if current else [hidden],
        overview_pages=[1, 2],
        open_pairs=1,
        independent_notes=[],
        evidence_sha256=hashlib.sha256(evidence.encode()).hexdigest(),
    )
    if current:
        prompt, local, _ = build(packet.index)
        schema = provider_schema(local)
    else:
        prompt = membership_input.render_prompt(catalog, plan, audit)
        schema = membership_input.contract()[1]
    request = dict(
        membership_stage="primary",
        model=adapter.CLAUDE_HAIKU_MODEL,
        max_tokens=2048,
        system=[dict(type="text", text=prompt)],
        messages=[dict(role="user", content=content)],
        output_config={"format": {"type": "json_schema", "schema": deepcopy(schema)}},
    )
    verify = partial(
        membership_input.check_delivery,
        crops=crops,
        overviews=pages,
        catalog=catalog,
        delivery=None if current else plan,
        packet=packet,
        input_audit=audit,
        overview_audit=[
            dict(page_number=n, overlays=[
                dict(group_id=uid, label=aliases[uid]) for uid, group in catalog.items()
                if group["page_number"] == n and uid != stamp
            ]) for n in (1, 2)
        ] if current else None,
    )
    return request, verify


def test_joint_overview_labels_are_bound_to_their_page_and_source(joint_request):
    request, verify = joint_request
    pages = verify.keywords["overview_audit"]
    if pages is None:
        # The legacy delivery has no short labels.
        adapter.plan_membership_request(request, [(64, 64)] * 7, pytest.fail, verify_delivery=verify)
        return
    for failure in ("long", "swapped", "missing", "duplicate", "wrong page"):
        broken = deepcopy(pages)
        labels = broken[0]["overlays"]
        if failure == "long":
            labels[0]["label"] = labels[0]["group_id"]
        elif failure == "swapped":
            labels[0]["label"], labels[1]["label"] = labels[1]["label"], labels[0]["label"]
        elif failure == "missing":
            labels.pop()
        elif failure == "duplicate":
            labels.append(labels[0])
        else:
            broken[0]["page_number"] = 2
        with pytest.raises(ValueError, match="Membership overview labels"):
            adapter.plan_membership_request(request, [(64, 64)] * 8, pytest.fail,
                                            verify_delivery=partial(verify, overview_audit=broken))


def test_final_membership_body_reaches_sdk_exactly_once(joint_request):
    request, verify = joint_request
    current = verify.keywords["packet"] is not None
    plan = adapter.plan_membership_request(request, [(64, 64)] * (8 if current else 7), pytest.fail, verify_delivery=verify)
    receipt = plan["delivery"]
    seen = []

    class Captured(BaseException):
        pass

    def intercept(req):
        body = json.loads(req.content)
        assert req.url.host == "membership.invalid" and body.pop("stream") is True
        seen.append(hashlib.sha256(adapter._canonical_json(body).encode()).hexdigest())
        assert body["output_config"]["effort"] == receipt["effort"] == "low"
        content = body["messages"][0]["content"]
        assert "all comparisons" in content[0]["text"]
        if current:
            assert [v["text"] for v in content[2:10:2]] == [
                "Product View 1.1, PDF page 1", "Supporting Evidence 1.2, PDF page 1",
                "Supporting Evidence 1.3, PDF page 1", "Document Context 1.4, PDF page 1",
            ]
            assert content[12]["text"] == "Product View 2.1, PDF page 2"
            assert content[14]["text"] == "Product View 2.2, PDF page 2"
            assert body["output_config"]["format"]["schema"] == request["output_config"]["format"]["schema"]
            assert body["system"] == request["system"]
        else:
            assert [v["text"] for v in content[2:10:2]] == [
                "Product View sheet-1-view-1, PDF page 1",
                "Supporting Evidence sheet-1-view-2, PDF page 1",
                "Supporting Evidence sheet-1-view-3, PDF page 1",
                "Document Context sheet-1-view-4, PDF page 1",
            ]
        assert content[10]["text"].startswith("PDF page 2 full-page context")
        if not current:
            assert content[12]["text"] == "Product View sheet-2-view-1, PDF page 2"
        assert receipt["image_order"] == [
            "page-1",
            "sheet-1-view-1",
            "sheet-1-view-2",
            "sheet-1-view-3",
            "sheet-1-view-4",
            "page-2",
            "sheet-2-view-1",
        ] + (["sheet-2-view-2"] if current else [])
        raise Captured

    with httpx.Client(transport=httpx.MockTransport(intercept)) as http:
        with anthropic.Anthropic(
            api_key="offline", base_url="https://membership.invalid", max_retries=0, http_client=http
        ) as client:
            request["expected_membership_sha256"] = receipt["request_sha256"]
            with pytest.raises(Captured):
                adapter.create_claude_message_streamed(client, **request)
            request["max_tokens"] += 1
            with pytest.raises(ValueError, match="changed after validation"):
                adapter.create_claude_message_streamed(client, **request)
    assert seen == [receipt["request_sha256"]]


@pytest.mark.parametrize(
    "defect",
    [
        "role",
        "page",
        "swapped images",
        "missing crop",
        "duplicate crop",
        "overview",
        "missing overview",
        "misplaced overview",
        "mime",
        "empty",
        "handoff",
        "prompt",
        "schema",
        "extra message",
    ],
)
def test_malformed_delivery_stops_before_count_or_generation(joint_request, defect, monkeypatch):
    request, verify = joint_request
    blocks = request["messages"][0]["content"]
    if defect == "role":
        blocks[4]["text"] = "Object View sheet-1-view-2, PDF page 1"
    elif defect == "page":
        blocks[4]["text"] = blocks[4]["text"].replace("page 1", "page 2")
    elif defect == "swapped images":
        blocks[3], blocks[5] = blocks[5], blocks[3]
    elif defect == "missing crop":
        del blocks[2:4]
    elif defect == "duplicate crop":
        blocks[4:6] = blocks[2:4]
    elif defect == "overview":
        blocks[0]["text"] = "PDF page 1 full-page context. It orients fixed View relationships only."
    elif defect == "missing overview":
        del blocks[:2]
        del verify.keywords["overviews"][0]
        verify.keywords["input_audit"]["overview_pages"] = [2]
    elif defect == "misplaced overview":
        blocks[2:12] = blocks[10:12] + blocks[2:10]
    elif defect == "mime":
        blocks[5]["source"]["media_type"] = "image/png"
    elif defect == "empty":
        blocks[5]["source"]["data"] = ""
    elif defect == "handoff":
        blocks[-1]["text"] = blocks[-1]["text"].replace("Q001", "Q002")
    elif defect == "prompt":
        request["system"][0]["text"] += " Only use fixed pairs."
    elif defect == "schema":
        field = "items" if verify.keywords["packet"] else "answers"
        request["output_config"]["format"]["schema"]["properties"][field]["items"]["description"] = "Skip."
    elif defect == "extra message":
        request["messages"].append(request["messages"][0])
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: pytest.fail("client reached"))
    with pytest.raises(ValueError, match="Membership"):
        adapter.plan_membership_request(request, [], pytest.fail, verify_delivery=verify)


def test_issued_prompt_and_schema_share_the_exact_tasks_and_vocabulary(joint_request):
    request, check = joint_request
    prompt = request["system"][0]["text"]
    if check.keywords["packet"]:
        schema = request["output_config"]["format"]["schema"]
        assert schema["required"] == ["pair_decisions", "items", "unrelated", "review_required"]
        assert schema["properties"]["pair_decisions"] == {"type": "array", "items": {"$ref": "#/$defs/decision"}}
        assert schema["$defs"]["pair_id"] == {"type": "string"}
        assert schema["$defs"]["decision"]["required"] == ["pair_id", "verdict", "criteria", "basis", "refs"]
        assert "pair_refs" in schema["$defs"]["item"]["required"]
        assert all(name in prompt for name in schema["$defs"]["decision"]["properties"]["verdict"]["enum"])
        assert all(field not in prompt for field in ("SOLO", "SOURCE (", "FIXED", "task_id"))
        return
    # Retain the archived observation contract for comparative replays only.
    assert "OPEN Q and X comparisons: 1." in prompt
    assert "SOLO (1): sheet-1-view-1" in prompt
    assert "SOURCE (2): sheet-1-view-2, sheet-1-view-3" in prompt
    assert "{WORKLIST}" not in prompt
    schema = request["output_config"]["format"]["schema"]
    assert (
        list(schema["properties"])
        == schema["required"]
        == ["answers","issues"]
    )
    props=schema["properties"]
    task=props["answers"]["items"]
    assert list(task["properties"])==task["required"]==["task_id","facts","pair_refs"]
    fact=task["properties"]["facts"]["items"]
    assert set(fact["required"])=={"criterion","kind","observation","refs"}
    assert all(v in prompt for v in fact["properties"]["criterion"]["enum"])
    assert {"source_id","target_id"}<=fact["properties"].keys()
    assert "pair_decisions" not in json.dumps(request)
    assert "verdict" not in json.dumps(schema)
    for retired in [
        "insufficient_evidence",
        "island_actions",
        "source_ownership",
        "unused_sources",
        "if_unassigned",
    ]:
        assert retired not in json.dumps(request)
    assert "Cite the full" not in " ".join(
        membership_input.fingerprint_lines([], {"values": []}, "mm", [], {})
    )
    audit = {**check.keywords["input_audit"], "independent_notes": ["note-1"]}
    extra = membership_input.render_prompt(check.keywords["catalog"], check.keywords["delivery"], audit)
    assert "SOURCE (3): sheet-1-view-2, sheet-1-view-3, note-1" in extra
