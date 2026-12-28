"""Detection 14.6. Exercise the boundaries between independent stages."""

import pytest

from agents import anthropic_adapter as aa, detection_cpu as cpu
from agents import detection_coordinate_ocr as rapid
from agents.detection_page_fusion import _clusters
from agents.detection_observations import separate_word_and_punctuation
from agents.island_discovery import no_mistake_evidence
from agents.ocr_conflicts import comparable_alternatives
from agents.membership_inventory import is_membership_view


def atom(word, text, **fields):
    return dict(
        dict(
            source="google_page",
            page_number=2,
            word_number=word,
            paragraph=3,
            tile=None,
            text=text,
            reading_id=str(word),
            bbox=dict(top_left_x=8, top_left_y=2, bottom_right_x=34, bottom_right_y=15),
        ),
        **fields,
    )


def test_paragraph_word_and_punctuation_keep_both_readings():
    for word, mark in [("MATERIAL", "("), ("שיש", "."), ("металл", ")")]:
        a, b = atom(2, word), atom(4, mark)
        for pair in ((a, b), (b, a)):
            assert not comparable_alternatives(*pair)
            assert [len(g) for g in _clusters(pair)] == [1, 1]
    a, b = atom(2, "steel"), atom(4, ")")
    for change in (dict(source="other"), dict(derived_line=True), dict(paragraph=None), dict(tile=2)):
        assert not separate_word_and_punctuation(a, dict(b, **change))


def test_keep_conflicts_with_meaning():
    for x, y in (("10", "-10"), ("2", "3"), ("MDF", "HDF"), ("AB-1", "AB-2"), ("MDF", "-"), ("M6", "(")):
        a, b = atom(1, x), atom(3, y)
        assert not separate_word_and_punctuation(a, b)
        assert comparable_alternatives(a, b)


def test_no_mistake_records_the_remaining_signals_without_an_edit():
    target = dict(
        p=2,
        z="p2z1",
        reasons=["merged"],
        cr=["a"],
        box=[0, 0, 100, 80],
        gutter=[42, 0, 58, 80],
        outlines=[[0, 0, 40, 40], [60, 0, 100, 40]],
    )

    def card(b):
        return dict(bbox=b, core_bbox=b)

    single = [card(target["box"])]
    assert no_mistake_evidence(target, single, [])["shared_core_across_gutter"]
    separate = [card(q) for q in target["outlines"]]
    assert not no_mistake_evidence(target, separate, [])["shared_core_across_gutter"]
    missing = no_mistake_evidence(target, separate[:1], ["a"])
    assert not missing["zone_covered"] and missing["uncovered_outlines"] == 1
    assert missing["unassigned_cr"] == ["a"]


def test_all_images_and_only_existing_eligible_ids():
    groups = [
        dict(group_id=f"sheet-1-view-{i}", role=r, representation_kind=t)
        for i, (r, t) in enumerate(
            [
                ("Product View", "top_view"),
                ("Supporting Evidence", "section"),
                ("Document Context", "title_block"),
                ("Document Context", "floor_plan"),
                ("Supporting Evidence", "render"),
            ],
            1,
        )
    ]
    crops = [dict(group_id=g["group_id"], page_number=1, bytes=b"x") for g in groups]
    eligible = {g["group_id"] for g in groups if is_membership_view(g)}
    items = aa.membership_image_inventory(crops, groups, eligible)
    blocks = aa.build_detection_v5_membership_content_blocks(
        view_crops=items, page_context_images=[], user_text="inventory"
    )
    assert len(blocks) == 11
    assert [q["text"].split(" sheet-")[0] for q in blocks[:-1:2]] == [
        "Object View",
        "Supporting Evidence",
        "Document Context",
        "Reference plan",
        "Object View",
    ]
    assert eligible == {"sheet-1-view-1", "sheet-1-view-5"}
    with pytest.raises(ValueError, match="inventory"):
        aa.membership_image_inventory(crops[1:] + crops[-1:], groups, eligible)


def test_cpu_deltas_and_overlapping_workers(monkeypatch):
    def read(p):
        return {
            "cpu.max": "200000 100000",
            "cpu.stat": "usage_usec 33\nthrottled_usec 13\nnr_throttled 2",
            "loadavg": "1 2 3 4/300 42",
        }[p.name]

    monkeypatch.setattr(cpu.Path, "read_text", read)
    item = cpu.interval(dict(cpu.sample(), usage_usec=2, throttled_usec=7, nr_throttled=1))
    assert item["cpu_limit"] == 2 and item["cgroup_throttled_usec"] == 6
    assert (
        item["host_runnable"] == [4, 4]
        and item["cgroup_nr_throttled"] == 1
        and item["cgroup_usage_usec"] == 31
    )

    def run(a, b):
        return dict(cpu=dict(start_monotonic=a, end_monotonic=b))

    assert (
        cpu.overlap_seconds({1: run(1, 4), 2: run(2, 5)}, dict(page_timings={1: [run(0, 3)], 2: [run(2, 6)]}))
        == 4
    )
    assert cpu.overlap_seconds({}, {}) is None


def test_finished_rapid_job_has_no_unpaid_tail(monkeypatch):
    monkeypatch.setattr(rapid, "read_page_labels", lambda *_: ((20, 30), []))
    job = rapid.CoordinateOCR()
    job.available = job.enabled = True
    job.submit(1, b"")
    next(iter(job.pending)).result(timeout=3)
    _, audit = job.collect([dict(page_number=1, dimensions=dict(width=20, height=30))])
    assert audit["status"] == "complete" and audit["last_finish_vs_collect_seconds"] <= 0
    assert audit["join_seconds"] >= 0
    first = audit["page_timings"][1][0]
    assert first["queue_seconds"] >= 0 and first["cpu"]["end_monotonic"] >= first["cpu"]["start_monotonic"]
