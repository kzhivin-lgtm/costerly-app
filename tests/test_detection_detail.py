from io import BytesIO

from PIL import Image, ImageDraw
import pytest

from agents.detection_detail import verify_detail_parents
from agents.detection_shared_sources import KEYS


def box(*coords):
    return dict(zip(KEYS, coords))


def example():
    img = Image.new("RGB", (200, 100), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle((2, 2, 99, 94), outline="black")
    draw.rectangle((20, 20, 40, 40), outline="blue")
    draw.rectangle((133, 33, 187, 82), outline="blue")
    draw.line((140, 35, 183, 76), fill="black")
    out = BytesIO()
    img.save(out, "PNG")
    parent = dict(group_id="whole", page_number=1, bbox=box(2, 2, 99, 94), representation_kind="elevation")
    child = dict(group_id="joint", page_number=1, bbox=box(130, 30, 190, 85), representation_kind="detail",
                 detail_parent=dict(page=1, area=[100, 200, 200, 400], feature="square fixing plate",
                                    clarifies="diagonal fixing", projection="section"))
    return [parent, child], [out.getvalue()], {1: {"width": 200, "height": 100}}


def unused(*args):
    pytest.fail("No verifier call expected")


def test_detail_requires_a_unique_physical_parent_and_independent_confirmation():
    groups, images, frames = example()

    def read(content, ids):
        assert ids == ["joint"]
        assert [block["type"] for block in content] == ["text", "image", "image", "image"]
        return {"joint": dict(confirmed=True, matched_feature="square plate", added_information="diagonal fixing")}, {}

    rows, calls = verify_detail_parents(groups, images, frames, read)
    assert len(calls) == 1
    assert rows[0]["status"] == "verified" and rows[0]["parent"] == "whole"
    assert rows[0]["parent_bbox"] == box(20, 20, 40, 40)
    assert groups[1]["representation_kind"] == "detail"
    assert groups[0]["representation_kind"] == "elevation"


@pytest.mark.parametrize("case", ["missing", "self", "whole", "off_sheet", "ambiguous", "cycle", "unreadable"])
def test_unproved_detail_retains_a_view_and_skips_verification(case):
    groups, images, frames = example()
    child = groups[1]
    proof = child["detail_parent"]
    if case == "missing":
        del child["detail_parent"]
    elif case == "whole":
        proof["area"] = [10, 20, 495, 940]
    elif case == "off_sheet":
        proof["page"] = 3
    elif case == "self":
        groups.pop(0)
    elif case == "ambiguous":
        groups.append({**groups[0], "group_id": "other"})
    elif case == "cycle":
        groups[0].update(representation_kind="detail", detail_parent={**proof, "area": [680,360,750,430]})
    elif case == "unreadable":
        images = [b"unreadable"]
    rows, calls = verify_detail_parents(groups, images, frames, unused)
    assert not calls and all(r["status"] == "unproved" for r in rows)
    assert child["representation_kind"] == ("technical_drawing" if case == "missing" else "section")
    assert child["group_id"] == "joint" and child["bbox"] == box(130, 30, 190, 85)


@pytest.mark.parametrize("answer", [{}, {"confirmed": False}, {"confirmed": True, "matched_feature": "same",
                         "added_information": ""}, {"confirmed": True, "matched_feature": "same",
                         "added_information": "same"}])
def test_unconfirmed_or_incomplete_visual_verdict_keeps_projection(answer):
    groups, images, frames = example()
    rows, _ = verify_detail_parents(groups, images, frames, lambda *args: ({"joint": answer}, {}))
    assert rows[0]["status"] == "unproved" and groups[1]["representation_kind"] == "section"
