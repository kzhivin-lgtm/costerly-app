import pytest

from agents.detection_dimension_anchors import neighbor_spans, positioned_occurrences
from agents.detection_membership_v11 import localize, validate_document_claims
from agents.document_identity import unknown_document_identity, validate_document_identity
from use_cases.object_names import object_display_name


@pytest.mark.parametrize("order", [(740, 490), (490, 740)])
def test_one_printed_dimension_cannot_be_its_own_neighbour(order):
    def measurement(value, slot):
        return dict(value_mm=value, ambiguity_key=str(slot), source_fact_ids=[str(value)],
                    normalized_bbox=dict(top_left_x=slot/10, bottom_right_x=slot/10 + .01,
                                         top_left_y=.2, bottom_right_y=.22))
    readings = [measurement(370, 1), *(measurement(v, 2) for v in order), measurement(610, 3)]
    spans = neighbor_spans(positioned_occurrences(dict(occurrences=readings)), set())
    assert set(spans) == {(370, 740), (370, 490), (740, 610), (490, 610)}
    assert len(readings) == 4


@pytest.mark.parametrize("missing", [False, True])
def test_mixed_citations_keep_only_their_own_printed_evidence(missing):
    pages = dict.fromkeys(["a", "b", "c", "plan"], 3)
    labels = {"a": ("item", "1"), "b": ("item", "2"), "c": ("item", "2")}
    captions = {k: dict(label=k.upper(), fact_id="s"+k) for k in labels}
    facts = {"s"+v: dict(visual_group_id=v, page_number=3) for v in labels}
    refs = ["registry_view:"+v for v in pages] + (["sa", "sb"] if missing else list(facts))
    row = dict(source_fact_ids=refs, observation="Labelled elevations", evidence_type="explicit_document_relation")
    payload = dict(object_hypotheses=[dict(group_ids=list(pages), evidence=[row])])
    localize(payload, view_pages=pages, facts=facts, labels=labels, captions=captions)
    validate_document_claims(payload, labels, captions)
    if missing:
        assert not payload["object_hypotheses"]
    else:
        group, = payload["object_hypotheses"]
        assert group["group_ids"] == ["b", "c"]
        assert group["evidence"][0]["source_fact_ids"] == ["sb", "sc"]


def test_empty_client_and_invalid_role_are_isolated():
    raw = unknown_document_identity()
    raw["client"]["value"] = "  "
    raw["design_partner"].update(value="Sheet", source_page=10, source_label="Revision")
    raw["project_name"].update(value="Studio G", source_page=1, source_label="Project", source_corner="overview")
    audit = {}
    clean = validate_document_identity(raw, allowed_pages={1}, allowed_corners={"overview"}, field_audit=audit)
    assert clean["project_name"]["value"] == "Studio G"
    assert clean["client"]["value"] == clean["design_partner"]["value"] == "unknown"
    assert audit["client"]["decision"] == "empty normalized to unknown"
    assert audit["design_partner"]["decision"] == "rejected"


@pytest.mark.parametrize("code", ["ab-02", "nB.09", "נ-02", "N56"])
def test_authored_prefix_is_verbatim(code):
    assert object_display_name(code+" base cabinet") == code+" Base Cabinet"
