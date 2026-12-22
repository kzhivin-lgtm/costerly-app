"""Offline model-boundary checks. No customer names, data, or network."""
import json
from contextlib import nullcontext
from copy import deepcopy
from types import SimpleNamespace

import pytest
from anthropic.types import Message, TextBlock, Usage

from agents import anthropic_adapter as adapter, compact_json, detection_version
from agents.ocr_adapter import normalize_mistral_ocr_response
from agents.ocr_contract import OCR_PROFILE_ANNOTATED_PAGE, build_mistral_ocr_request
from use_cases.labor9 import front_ai, lab


@pytest.fixture(autouse=True)
def candidate(monkeypatch):
    monkeypatch.setattr(detection_version, "DETECTION_1120", True)


def request(schema):
    return dict(model="claude-sonnet-4-6", messages=[dict(role="user", content="evidence")],
                max_tokens=8192, system="read", thinking={"type":"disabled"},
                output_config={"format":{"type":"json_schema","schema":schema}})


def message(raw, reason="end_turn"):
    return Message(id="m", model="claude-sonnet-4-6", type="message", role="assistant",
                   content=[TextBlock(text=raw, type="text")], stop_reason=reason,
                   usage=Usage(input_tokens=11,output_tokens=12))


def test_previous_versions_keep_their_original_request_and_reply(monkeypatch):
    monkeypatch.setattr(detection_version, "DETECTION_1120", False)
    call = request(lab.schema())
    wire, inverse = compact_json.prepare(call)
    assert wire is call and inverse is None
    response = message("{}")
    assert compact_json.restore(response, inverse) is response


@pytest.mark.parametrize("schema", [
    adapter.detection_v5_discovery_json_schema(include_document_scope=False),
    adapter.detection_v5_discovery_json_schema(include_document_scope=True),
    adapter.DETECTION_V67_MISTRAL_ANCHOR_DISCOVERY_JSON_SCHEMA,
    adapter.DETECTION_V5_MEMBERSHIP_JSON_SCHEMA,
    lab.schema(), front_ai.schema(),
])
def test_short_schema_is_reversible_and_preserves_optional_fields_and_enums(schema):
    def example(node, optional):
        if "enum" in node:
            return node["enum"][0]
        if node["type"] == "object":
            return {name:example(child, optional) for name,child in node["properties"].items()
                    if optional or name in node["required"]}
        if node["type"] == "array":
            return [example(node["items"], optional) for _ in range(2)]
        return {"string":"אב 12 мм","integer":12,"number":0.5,"boolean":False}[node["type"]]

    def encode(original, fields):
        if isinstance(fields, tuple):
            return [original[key] for key in fields]
        if isinstance(fields, list):
            return [encode(row, fields[0]) for row in original]
        if isinstance(fields, dict):
            return {key:encode(original[name],sub) for key,(name,sub) in fields.items() if name in original}
        return original

    call = request(adapter.strip_schema_for_claude(schema))
    previous = deepcopy(call)
    wire, inverse = compact_json.prepare(call)
    assert call == previous and call["messages"] == wire["messages"]
    assert wire["max_tokens"] == 8192 and wire["thinking"] == call["thinking"]
    assert json.dumps(call).count('"enum"') == json.dumps(wire).count('"enum"')
    for optional in (True,False):
        original = example(schema, optional)
        short = json.dumps(encode(original, inverse), separators=(",",":"))
        assert len(short) < len(json.dumps(original, separators=(",",":")))
        restored = compact_json.restore(message(short), inverse)
        assert json.loads(restored.content[0].text) == original
        assert restored.usage.output_tokens == 12


def test_sync_and_stream_replies_use_the_same_format_and_original_budget():
    schema = {"type":"object","properties":{"boxes":{"type":"array","items":{
        "type":"object","properties":{k:{"type":"integer"} for k in ("l","t","r","b")},
        "required":["l","t","r","b"]}}},"required":["boxes"]}
    call = request(schema)
    raw = message('{"boxes":[[4,8,10,20]]}')
    sent = []

    class Stream:
        request_id = "req"
        def __iter__(self):
            return iter(())
        def get_final_message(self):
            return raw

    provider = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw:sent.append(kw) or raw,
        stream=lambda **kw:sent.append(kw) or nullcontext(Stream()),
        count_tokens=lambda **kw:sent.append(kw) or SimpleNamespace(input_tokens=10)))
    one = adapter.create_claude_message(provider, **call)
    two, diagnostics = adapter.create_claude_message_streamed(provider, membership_stage="primary", **call)
    assert one.content == two.content and raw.content[0].text == '{"boxes":[[4,8,10,20]]}'
    assert json.loads(one.content[0].text)["boxes"] == [dict(l=4,t=8,r=10,b=20)]
    assert sent[0] == sent[1]
    assert diagnostics["membership_request"]["request_sha256"] == adapter._sha256_text(adapter._canonical_json(sent[1]))
    assert adapter._v641_count_input_tokens(client=provider, **{
        k:call[k] for k in ("model","system","messages","output_config")}) == 10
    assert all(sent[2][k] == sent[0][k] for k in ("system","messages","output_config"))
    cutoff = message('{"boxes":[[4,8,', "max_tokens")
    _, inverse = compact_json.prepare(call)
    assert compact_json.restore(cutoff, inverse) is cutoff
    with pytest.raises(ValueError):
        compact_json.restore(message('{"boxes":[[4,8,10]]}'), inverse)


def test_prompt_only_and_earlier_replies():
    wire, inv = compact_json.prepare({"system":[{"type":"text","text":"legacy"}]})
    assert len(wire["system"]) == 2
    response = message('{"parts":{"@":["role","mm"],"=":[["side",500],["shelf",300]]}}')
    original = {"parts":[{"role":"side","mm":500},{"role":"shelf","mm":300}]}
    assert json.loads(compact_json.restore(response, inv).content[0].text) == original
    existing = message(json.dumps(original))
    assert compact_json.restore(existing, inv) is existing


def test_mistral_configurable_ocr_keeps_the_raw_receipt_and_expands_only_annotations():
    profile = OCR_PROFILE_ANNOTATED_PAGE
    request_body = build_mistral_ocr_request(model="ocr", document_url="data:image/png;base64,x",profile=profile)
    schema = request_body["bbox_annotation_format"]["json_schema"]["schema"]
    assert schema["properties"]["literal_items"]["items"]["required"] == ["a","b","c"]
    annotation = json.dumps({"literal_items":[{"a":"100","b":"dimension","c":None}]})
    raw = {"pages":[{"index":0,"images":[{"id":"i","image_annotation":annotation}]}]}
    saved = deepcopy(raw)
    result = normalize_mistral_ocr_response(raw, file_name="x.png", file_bytes=b"x", model="ocr",
                                            elapsed_seconds=1.0,profile=profile)
    assert raw == result["raw_response"] == saved
    decoded = json.loads(result["pages"][0]["images"][0]["image_annotation"])
    assert decoded == {"literal_items":[{"text":"100","category":"dimension","bbox_1000":None}]}


@pytest.mark.parametrize("sparse", [False,True])
def test_1121_changes_only_discovery_prompt_in_both_routes(monkeypatch,sparse):
    class Captured(Exception):
        pass
    calls=[]
    def capture(client, **kw):
        calls.append(kw)
        raise Captured
    monkeypatch.setattr(adapter,"get_anthropic_client",lambda:object())
    monkeypatch.setattr(adapter,"create_claude_message_streamed",capture)
    monkeypatch.setattr(adapter,"DETECTION_1117",True)
    package = {"pages":[{"page_number":1,"blocks":[{
        "type":"image","content":"elevation","top_left_x":10,"top_left_y":20,
        "bottom_right_x":480,"bottom_right_y":350}]}]} if sparse else None
    for active in (False,True):
        monkeypatch.setattr(detection_version,"DETECTION_1121",active)
        with pytest.raises(Captured):
            adapter.run_anthropic_detection_visual_registry_agent(
                file_name="drawing.pdf", company_id="001",file_bytes=b"pdf",
                regions=[],page_images=[b"page"],ocr_package=deepcopy(package),
                model="claude-sonnet-4-6" if sparse else "claude-haiku-5-5",
                document_category="ada_sparse_multi_object" if sparse else "ordinary_object_set",
                mistral_anchor_admission=sparse)
    before,after = calls
    old = before.pop("system")[0]["text"]
    new = after.pop("system")[0]["text"]
    assert "finish legend showing only swatches" in old
    assert "finish specification" in new and "explicitly ordered" in new and "document_context" in new
    assert ("MISTRAL ANCHOR ADMISSION" in new)==sparse
    assert before==after
    assert compact_json.prepare(after)[1]


def test_finish_specification_context_keeps_source_words_and_target():
    from agents.detection_view_text import annotation_regions
    box = dict(top_left_x=30,top_left_y=20,bottom_right_x=200,bottom_right_y=90)
    group = dict(group_id="S",page_number=1,bbox=box,representation_kind="material_sample",
                 evidence_class="document_context",visual_description="Finish specification for assembly B")
    fact = dict(fact_id="P",kind="text",page_number=1,bbox=box,text="B · פורניר אלון")
    note, = annotation_regions([group],[fact])
    assert note["source_facts"]==[fact] and not note["administrative"]
    assert note["bbox"]==box and note["description"]==group["visual_description"]
    assert not annotation_regions([dict(group,evidence_class="object_evidence")],[])
