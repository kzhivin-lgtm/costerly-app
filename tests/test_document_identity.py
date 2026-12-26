from io import BytesIO

from PIL import Image
import pytest

from agents.document_identity import (
    build_document_identity_title_block_crops,
    document_identity_multilingual_signal,
    derive_document_identity_from_ocr,
    merge_document_identity_fallback,
    unknown_document_identity,
    validate_document_identity,
)


def _page_image() -> bytes:
    image = Image.new("RGB", (1600, 1000), "white")
    output = BytesIO()
    image.save(output, format="JPEG")
    return output.getvalue()


def test_document_identity_samples_initial_and_final_pages_as_corner_crops():
    crops, audit = build_document_identity_title_block_crops([_page_image()] * 5)

    assert {(crop["page_number"], crop["corner"]) for crop in crops} == {
        (page, corner)
        for page in (1, 2, 3, 5)
        for corner in ("top_left", "top_right", "bottom_left", "bottom_right")
    }
    assert len(audit) == 16


def test_document_identity_requires_an_explicit_visible_label_for_known_value():
    identity = unknown_document_identity()
    identity["project_name"] = {
        "value": "ROOMS", "source_page": 2,
        "source_corner": "bottom_left", "source_label": "PROJECT",
    }

    assert validate_document_identity(
        identity,
        allowed_pages={1, 2},
        allowed_corners={"bottom_left"},
    )["project_name"]["value"] == "ROOMS"

    identity["design_partner"] = {
        "value": "Hasolelim_Carpentry", "source_page": 2,
        "source_corner": "bottom_left", "source_label": "FILE NAME",
    }
    audit = {}
    clean = validate_document_identity(identity, allowed_pages={1, 2}, allowed_corners={"bottom_left"}, field_audit=audit)
    assert clean["project_name"] == identity["project_name"]
    assert clean["design_partner"] == unknown_document_identity()["design_partner"]
    assert "non-identity" in audit["design_partner"]["error"]


def test_citation_on_an_absent_role_keeps_other_supported_document_fields():
    identity = unknown_document_identity()
    identity["project_name"] = dict(value="Project Y", source_page=1, source_corner="overview", source_label="Project")
    identity["design_partner"] = dict(value="Example Design Studio", source_page=1, source_corner="ocr_rows",
                                      source_label="design studio")
    identity["client"] = dict(value="Unknown", source_page=1, source_corner="overview", source_label="Client")
    result = validate_document_identity(identity, allowed_pages={1}, allowed_corners={"overview", "ocr_rows"})
    assert result["client"] == unknown_document_identity()["client"]
    assert result["project_name"] == identity["project_name"]
    assert result["design_partner"] == identity["design_partner"]


@pytest.mark.parametrize(("role", "accepted"), [("PROJECT", True), ("Studio contact address", False)])
def test_project_location_validates_its_own_role(role, accepted):
    identity = unknown_document_identity()
    identity["project_name"] = dict(value="RIVER", source_page=1, source_corner="overview", source_label="PROJECT")
    identity["project_address"] = dict(value="Maple Avenue", source_page=1, source_corner="overview", source_label=role)
    audit = {}
    result = validate_document_identity(identity, allowed_pages={1}, allowed_corners={"overview"}, field_audit=audit)
    assert result["project_name"]["value"] == "RIVER"
    assert ("project_address" in result) is accepted
    assert audit["project_address"]["decision"] == ("accepted" if accepted else "rejected")


def test_visual_identity_fallback_fills_only_unknown_deterministic_fields():
    deterministic = unknown_document_identity()
    deterministic["project_name"] = {
        "value": "Known project", "source_page": 2,
        "source_corner": "ocr_title_block", "source_label": "PROJECT",
    }
    visual = unknown_document_identity()
    visual["project_name"] = {
        "value": "Wrong replacement", "source_page": 1,
        "source_corner": "top_right", "source_label": "OBJEKTS",
    }
    visual["client"] = {
        "value": "MAGNUM SOCIAL & MEDICAL CARE SIA", "source_page": 3,
        "source_corner": "bottom_right", "source_label": "PASŪTĪTĀJS",
    }

    merged = merge_document_identity_fallback(deterministic, visual)

    assert merged["project_name"] == deterministic["project_name"]
    assert merged["client"] == visual["client"]


def test_multilingual_identity_fallback_is_gated_by_fusion_text_not_unknown_fields():
    primary_only = document_identity_multilingual_signal({
        "evidence": {"text_blocks": [{"text": "PROJECT Rooms Заказ כמות"}]},
    })
    latvian = document_identity_multilingual_signal({
        "evidence": {"text_blocks": [{
            "text": " ".join([
                "DIZAINA AUTORS GATERIS WORKS PASŪTĪTĀJS MAGNUM",
            ] * 4),
        }]},
    })

    assert primary_only["eligible"] is False
    assert latvian["eligible"] is True


def test_document_identity_reads_project_only_from_explicit_ocr_title_block_label():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [{
            "page_number": 11,
            "text": (
                "<table><tr><td>PROJECT</td><td>שם העבודה</td></tr>"
                "<tr><td>ROOMS<br/>המוללים תל אביב</td></tr>"
                "<tr><td>FILE NAME</td><td>Hasolelim_Carpentry</td></tr></table>"
            ),
        }]}
    })

    assert result["model"] == "deterministic_ocr_title_block_v4_semantic_fallback"
    assert result["identity"]["project_name"]["value"] == "ROOMS"
    assert result["identity"]["client"]["value"] == "unknown"
    assert result["identity"]["design_partner"]["value"] == "unknown"


def test_document_identity_uses_repeated_explicit_order_as_project_identifier():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {"page_number": page, "text": f"<table><tr><td>Заказ</td><td>12-08</td></tr></table>"}
            for page in range(1, 7)
        ]}
    })

    assert result["identity"]["project_name"] == {
        "value": "Order 12-08",
        "source_page": 1,
        "source_corner": "ocr_title_block",
        "source_label": "ORDER",
    }


def test_document_identity_uses_repeated_explicit_title_as_project_name():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {
                "page_number": page,
                "text": (
                    "<table><tr><td>Title<br/>Офис</td>"
                    f"<td>Sheet<br/>{page}/5</td></tr></table>"
                ),
            }
            for page in range(1, 6)
        ]}
    })

    assert result["model"] == "deterministic_ocr_title_block_v4_semantic_fallback"
    assert result["identity"]["project_name"] == {
        "value": "Офис",
        "source_page": 1,
        "source_corner": "ocr_title_block",
        "source_label": "TITLE",
    }


def test_document_identity_does_not_promote_one_sheet_title_to_project():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {
                "page_number": 1,
                "text": "<table><tr><td>Title</td><td>Stair detail</td></tr></table>",
            },
            {"page_number": 2, "text": "<table><tr><td>Sheet</td><td>2</td></tr></table>"},
            {"page_number": 3, "text": "<table><tr><td>Sheet</td><td>3</td></tr></table>"},
        ]}
    })

    assert result["identity"]["project_name"]["value"] == "unknown"


def test_document_identity_prefers_explicit_project_over_repeated_title():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {
                "page_number": page,
                "text": (
                    "<table><tr><td>PROJECT</td><td>North Wing</td></tr>"
                    "<tr><td>Title</td><td>Office</td></tr></table>"
                ),
            }
            for page in range(1, 4)
        ]}
    })

    assert result["identity"]["project_name"]["value"] == "North Wing"
    assert result["identity"]["project_name"]["source_label"] == "PROJECT"


def test_document_identity_uses_semantic_title_block_roles_when_labels_are_absent():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {
                "page_number": 1, "text": "СТУДИЯ CALGEL",
                "bbox": {"top_left_x": 2600, "top_left_y": 1880, "bottom_right_x": 2800, "bottom_right_y": 1910},
            },
            {
                "page_number": 1, "text": "ПО АДРЕСУ: МОСКВА | ВОЛХОНКА, 3",
                "bbox": {"top_left_x": 2500, "top_left_y": 1930, "bottom_right_x": 2920, "bottom_right_y": 1960},
            },
            {
                "page_number": 1, "text": "ООО \\\"АРХИПРОБА\\\"",
                "bbox": {"top_left_x": 2850, "top_left_y": 2135, "bottom_right_x": 3070, "bottom_right_y": 2160},
            },
            {
                "page_number": 1, "text": "МЕБЕЛЬ / СТЕЙШН И ПОДДОНЫ",
                "bbox": {"top_left_x": 2260, "top_left_y": 2130, "bottom_right_x": 2610, "bottom_right_y": 2160},
            },
            {
                "page_number": 1, "text": "GSPublisherVersion 0.0.100.100",
                "bbox": {"top_left_x": 100, "top_left_y": 2210, "bottom_right_x": 3200, "bottom_right_y": 2230},
            },
        ]},
    })

    assert result["identity"]["design_partner"] == {
        "value": "ООО \\\"АРХИПРОБА\\\"", "source_page": 1,
        "source_corner": "ocr_title_block",
        "source_label": "SEMANTIC_DESIGN_ORGANIZATION",
    }
    assert result["identity"]["client"] == {
        "value": "СТУДИЯ CALGEL", "source_page": 1,
        "source_corner": "ocr_title_block",
        "source_label": "ADDRESS_ASSOCIATED_ORGANIZATION",
    }
    assert result["identity"]["project_name"] == {
        "value": "МЕБЕЛЬ / СТЕЙШН И ПОДДОНЫ", "source_page": 1,
        "source_corner": "ocr_title_block",
        "source_label": "TITLE_BLOCK_DOCUMENT_TITLE",
    }


def test_document_identity_uses_address_only_when_no_document_title_survives():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {
                "page_number": 1, "text": "АДРЕС: МОСКВА, ВОЛХОНКА, 3",
                "bbox": {"top_left_x": 2200, "top_left_y": 1900, "bottom_right_x": 3000, "bottom_right_y": 1930},
            },
            {
                "page_number": 1, "text": "Лист",
                "bbox": {"top_left_x": 2900, "top_left_y": 2000, "bottom_right_x": 3000, "bottom_right_y": 2030},
            },
            {
                "page_number": 1, "text": "GSPublisherVersion 0.0.100.100",
                "bbox": {"top_left_x": 100, "top_left_y": 2200, "bottom_right_x": 3200, "bottom_right_y": 2230},
            },
        ]},
    })

    assert result["identity"]["project_name"]["value"] == "АДРЕС: МОСКВА, ВОЛХОНКА, 3"
    assert result["identity"]["project_name"]["source_label"] == "ADDRESS_AS_PROJECT_FALLBACK"


def test_document_identity_uses_named_designer_as_partner_when_no_design_firm_exists():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {
                "page_number": 1, "text": "Дизайнер",
                "bbox": {"top_left_x": 2200, "top_left_y": 1900, "bottom_right_x": 2320, "bottom_right_y": 1930},
            },
            {
                "page_number": 1, "text": "Людмила Виноградова",
                "bbox": {"top_left_x": 2340, "top_left_y": 1900, "bottom_right_x": 2600, "bottom_right_y": 1930},
            },
            {
                "page_number": 1, "text": "GSPublisherVersion 0.0.100.100",
                "bbox": {"top_left_x": 100, "top_left_y": 2200, "bottom_right_x": 3200, "bottom_right_y": 2230},
            },
        ]},
    })

    assert result["identity"]["design_partner"] == {
        "value": "Людмила Виноградова", "source_page": 1,
        "source_corner": "ocr_title_block",
        "source_label": "SEMANTIC_DESIGN_PERSON",
    }


def test_document_identity_does_not_treat_one_order_label_as_document_project():
    result = derive_document_identity_from_ocr({
        "evidence": {"text_blocks": [
            {"page_number": 1, "text": "<table><tr><td>Заказ</td><td>12-08</td></tr></table>"},
            {"page_number": 2, "text": "<table><tr><td>Лист</td><td>2</td></tr></table>"},
            {"page_number": 3, "text": "<table><tr><td>Лист</td><td>3</td></tr></table>"},
        ]}
    })

    assert result["identity"]["project_name"]["value"] == "unknown"


@pytest.mark.parametrize("outcome", ["accepted", "bad_label", "truncated"])
def test_deferred_identity_records_evidence_and_decisions_on_both_outcomes(monkeypatch, outcome):
    import json
    from types import SimpleNamespace

    from agents import document_identity as reader
    from use_cases import rfq_processing as processing

    raw = unknown_document_identity()
    for row in raw.values():
        row["evidence_note"] = "No labelled value on the supplied page."
    raw["project_name"].update(value="Y", source_page=1, source_corner="overview",
                               source_label="File name" if outcome == "bad_label" else "Project",
                               evidence_note="Cover heading reads Project Y.")
    raw["client"].update(source_page=1, source_corner="overview")
    raw["design_partner"].update(value="Example Studio", source_page=1, source_corner="overview",
                                 source_label="Design studio", evidence_note="Issuing design studio imprint.")
    calls, events, writes = [], [], []

    def reply(_, **request):
        calls.append(request)
        data = '{"project_name":' if outcome == "truncated" else json.dumps(raw)
        return SimpleNamespace(model="claude-haiku-4-5", stop_reason="max_tokens" if outcome == "truncated" else "end_turn",
                               usage=SimpleNamespace(input_tokens=300, output_tokens=220),
                               content=[SimpleNamespace(type="text", text=data)])

    monkeypatch.setattr(reader, "get_anthropic_client", lambda: object())
    monkeypatch.setattr("agents.anthropic_adapter.create_claude_message_streamed", lambda *a,**kw:(reply(*a,**kw),{}))
    monkeypatch.setattr(processing, "insert_agent_usage_event", lambda _, event: events.append(event))
    monkeypatch.setattr(processing, "update_rfq_run_field_if_unchanged", lambda _, **kw: writes.append(kw) or True)
    result = processing._run_deferred_document_identity(client=None, company_id="test", run_id="test",
        file_name="sample.png", ocr_package={}, page_images=[_page_image()])
    assert len(calls) == len(events) == 1
    from config import CLAUDE_HAIKU_MODEL
    assert calls[0]["model"] == CLAUDE_HAIKU_MODEL
    assert "evidence_note" in calls[0]["output_config"]["format"]["schema"]["properties"]["client"]["required"]
    usage = events[0]["raw_usage"]
    diagnostics = usage["field_diagnostics"]
    assert usage["input_tokens"] == 300 and usage["output_tokens"] == 220
    if outcome == "truncated":
        assert diagnostics["stage"] == "decode_response" and diagnostics["stop_reason"] == "max_tokens"
        assert result["status"] == "failed" and not writes and not diagnostics["fields"]
        return
    fields = diagnostics["fields"]
    assert fields["client"]["decision"] == "unknown with citation removed"
    assert fields["client"]["source_page"] == 1 and fields["client"]["validated_value"] == "unknown"
    assert fields["design_partner"]["decision"] == "accepted"
    assert fields["design_partner"]["evidence_note"] == raw["design_partner"]["evidence_note"]
    if outcome == "bad_label":
        assert result["status"] == "succeeded"
        assert diagnostics["rejected_fields"] == ["project_name"]
        assert result["identity"]["project_name"] == unknown_document_identity()["project_name"]
        assert [(w["field"], w["value"]) for w in writes] == [("design_partner", "Example Studio")]
        assert fields["project_name"]["decision"] == "rejected" and "non-identity" in fields["project_name"]["error"]
    else:
        assert result["status"] == "succeeded" and diagnostics["stage"] == "validated"
        assert fields["project_name"]["decision"] == "accepted"
        assert usage["identity"]["client"] == unknown_document_identity()["client"]
        assert "evidence_note" not in usage["identity"]["design_partner"]
        assert {w["field"] for w in writes} == {"project_name", "design_partner"}


@pytest.mark.parametrize("role,expected", [
    ("Chief Arch.", "J. Heath"), ("Lead Architect", "J. Heath"), ("אדריכל אחראי", "J. Heath"),
    ("Главный архитектор", "J. Heath"), ("Drawn by", "unknown"), ("Contact", "unknown"),
])
def test_repeated_project_logo_needs_a_design_credit(role, expected):
    fields = unknown_document_identity()
    source = dict(source_page=1, source_corner="bottom_left")
    fields.update(project_name=dict(source, value="ECHO", source_label="Project"),
                  design_partner=dict(source, value="Echo", source_label="Echo logo imprint with office location"),
                  author=dict(source, value="J. Heath", source_label=role))
    def resolve():
        return validate_document_identity(fields, allowed_pages={1}, allowed_corners={"bottom_left"})
    assert resolve()["design_partner"]["value"] == expected
    fields["design_partner"]["source_label"] = "Echo Architects logo"
    assert resolve()["design_partner"]["value"] == "Echo"
    assert resolve()["author"] == fields["author"]


def test_missing_site_citation_needs_one_complete_local_project_cell():
    fields = unknown_document_identity()
    fields["project_name"] = dict(value="ECHO", source_page=2, source_corner="bottom_left",
                                  source_label="Project", evidence_note="ECHO with גבעת שמואל below")
    fields["project_address"] = dict(value="Givat Shmuel", source_page=0, source_corner="", source_label="",
                                     evidence_note="Project site גבעת שמואל")
    def line(text, x, y, page=2):
        return dict(text=text, page_number=page, coordinate_basis="page_pixels",
                    bbox=dict(top_left_x=x, top_left_y=y, bottom_right_x=x+60, bottom_right_y=y+20))
    label, name, place = line("PROJECT", 10, 110), line("ECHO", 90, 135), line("גבעת שמואל", 90, 160)
    audit = {}
    def resolve(*rows):
        package = {"evidence": {"paired_ocr": {"readings": [line("ECHO", 90, 5), name, *rows]}}}
        result = validate_document_identity(fields, allowed_pages={2}, allowed_corners={"bottom_left"},
                                            field_audit=audit, ocr_package=package)
        assert result["project_name"]["value"] == "ECHO"
        return result.get("project_address", {}).get("value")
    assert resolve(label, place) == "גבעת שמואל"
    assert audit["project_address"]["decision"] == "verified_project_subline"
    assert resolve(place) is None
    assert resolve(label, dict(place, page_number=1)) is None
    assert resolve(label, dict(place, bbox={})) is None
    assert resolve(label, line(place["text"], 200, 160)) is None
    assert resolve(label, line(place["text"], 90, 400)) is None
    assert resolve(label, place, line("ECHO", 93, 133)) is None
    fields["project_address"]["evidence_note"] = "Office address גבעת שמואל"
    assert resolve(label, place) is None
    fields["project_address"].update(value="Other site", source_page=2, source_label="Site", source_corner="bottom_left")
    assert resolve(label, place) == "Other site"
