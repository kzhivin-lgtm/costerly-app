import pytest

from agents.anthropic_adapter import _validate_discovery_page_coverage
from agents.detection_page_receipts import compile_page_receipts, preserves_page_views


def view(gid, page, x=0):
    return {"group_id": gid, "page_number": page, "bbox": {"top_left_x": x, "top_left_y": 1, "bottom_right_x": x+10, "bottom_right_y": 11}}


@pytest.mark.parametrize("wrong", [0, 2, -1, True, 1.5, None, "1", ["foreign"], ["b"], []])
def test_an_inconsistent_page_never_changes_a_neighbour(wrong):
    groups = [view("a", 4), view("b", 6)]
    result, issues = compile_page_receipts({"visual_groups": groups,
        "page_coverage": {"4": wrong, "6": 1, "7": 0}}, [4, 6, 7])
    assert issues[0]["page"] == 4
    assert result["visual_groups"] == groups
    assert _validate_discovery_page_coverage(result["page_coverage"], visual_groups=groups,
        expected_pages={4,6,7}, allow_omitted_pages=True) == [
        {"page_number": 6, "visual_group_ids": ["b"]}, {"page_number": 7, "visual_group_ids": []}]


def test_legacy_index_and_current_count_produce_the_same_authorized_islands():
    groups = [view("a", 4), view("b", 4, 23), view("c", 6)]
    expected = [{"page_number": 4, "visual_group_ids": ["a", "b"]},
                {"page_number": 6, "visual_group_ids": ["c"]}]
    for claims in ({"6": 1, "4": 2}, {"4":["b","a","b"], "6":["c"]}, expected):
        result, issues = compile_page_receipts({"visual_groups":groups, "page_coverage":claims}, [4,6])
        assert result["page_coverage"] == expected and not issues


def test_duplicate_sheet_and_unsupplied_sheet_cannot_confirm_a_missing_sheet():
    claims = [{"page_number":4,"visual_group_ids":[]}, {"page_number":4,"visual_group_ids":[]},
              {"page_number":6,"visual_group_ids":[]}]
    result, issues = compile_page_receipts({"visual_groups":[],"page_coverage":claims}, [4,7])
    assert result["page_coverage"] == []
    assert {i["reason"] for i in issues} == {"duplicate_page_receipt","unexpected_coverage_page"}


def test_ambiguous_primary_identity_cannot_enter_membership():
    groups = [view("a", 4), view("a", 6)]
    result, _ = compile_page_receipts({"visual_groups":groups, "page_coverage":{"4":1,"6":1}}, [4,6])
    with pytest.raises(ValueError, match="group IDs"):
        _validate_discovery_page_coverage(result["page_coverage"], visual_groups=groups, expected_pages={4,6})


def test_reread_requires_distinct_corroborating_views():
    original = [view("a", 4), view("b", 4, 35)]
    assert preserves_page_views(original, [view("y",4,36),view("x",4,1)], 4)
    assert not preserves_page_views(original, [view("x",4,1),view("y",4,15)], 4)
    assert not preserves_page_views(original, [], 4)
