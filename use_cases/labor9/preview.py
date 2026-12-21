"""One published File Review object. No Detection, estimate, parts or pricing writes."""
import base64
import json
import math
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from PIL import Image

from . import detection_input, lab, offline_understanding, understanding_handoff
from .labor91 import pipeline, projection


def authorize(client, scope):
    from db.company_access import assert_company_owner, assert_run_owned
    from use_cases.platform_admin import require_platform_access
    from . import pilot_owner, preview_enabled

    if not preview_enabled() or not all(scope.get(k) for k in ("user", "company", "run", "item")):
        raise PermissionError("Preview unavailable")
    if pilot_owner(scope["user"], scope["company"]):
        assert_company_owner(client, scope["user"], scope["company"])
    else:
        access = require_platform_access(client, scope["user"])
        if access.role != "platform_admin" or access.user_id != scope["user"]:
            raise PermissionError("Preview unavailable")
    assert_run_owned(client, scope["run"], scope["company"])


def _published(client, scope):
    from db.repositories import fetch_latest_ocr_result
    from db.company_access import assert_run_owned
    from use_cases.project_version_restore import restored_calculation_context

    company, run = scope["company"], scope["run"]
    rows = (client.table("rfq_detected_objects")
            .select("company_id,run_id,object_id,object_name,quantity,quantity_explicit,evidence_page_refs")
            .eq("company_id", company).eq("run_id", run).eq("object_id", scope["item"])
            .limit(2).execute().data)
    if len(rows or []) != 1:
        raise ValueError("Missing or ambiguous object")
    card, = rows
    lab.require((card["company_id"], card["run_id"], card["object_id"]) ==
                (company, run, scope["item"]), "foreign card")
    ocr = fetch_latest_ocr_result(client, run, company_id=company)
    if not ocr:
        context = restored_calculation_context(client, company_id=company, run_id=run)
        if context and context.get("source_evidence_approved_at"):
            run = context["source_evidence_run_id"]
            assert_run_owned(client, run, company)
            ocr = fetch_latest_ocr_result(client, run, company_id=company,
                                          before=context["source_evidence_approved_at"])
    facts = ((ocr or {}).get("ocr_result") or {}).get("evidence", {}).get("cycle_facts")
    lab.require(facts and ocr.get("ocr_event_id"), "missing Detection evidence")
    stamp = lab.snapshot_digest([card, ocr["ocr_event_id"], facts])
    return facts, dict(card, run_id=run, object_name=scope["name"], quantity=scope["quantity"]), stamp, ocr["ocr_event_id"]


@contextmanager
def _original(blob):
    with TemporaryDirectory(prefix="labor91-") as root:
        path = Path(root) / "source.pdf"
        path.write_bytes(blob)
        yield path


def _zooms(pack):
    for media in pack["media"]:
        with Image.open(BytesIO(base64.b64decode(media["png"], validate=True))) as image:
            w, h = image.size
            groups = defaultdict(list)
            for _, views, _, _, box, _ in pack["evidence"]["readings"]:
                if media["view"] not in views:
                    continue
                x, y, r, b = [n * size / 1000 for n, size in zip(box, (w, h, w, h))]
                pad = 225 if b - y > 1.3 * (r - x) else 135
                groups[int((x + r) * math.ceil(w / 600) / (2 * w))].append(
                    (x - 200, y - pad, r + 200, b + pad))
            for _, group in sorted(groups.items()):
                xs, ys, rs, bs = zip(*group)
                crop = (max(0, math.floor(min(xs))), max(0, math.floor(min(ys))),
                        min(w, math.ceil(max(rs))), min(h, math.ceil(max(bs))))
                detail = image.crop(crop)
                scale = min(2, 1500 / max(detail.size), math.sqrt(1400000 / math.prod(detail.size)))
                buf = BytesIO()
                detail.resize(tuple(max(1, round(s * scale)) for s in detail.size),
                              Image.Resampling.LANCZOS).save(buf, "PNG")
                frame = [round(v * 1000 / size) for v, size in zip(crop, (w, h, w, h))]
                yield media["view"], frame, base64.b64encode(buf.getvalue()).decode()


def request(pack, meta):
    from .production import PROMPT
    body = lab.request(pack, meta)
    body["system"] += PROMPT
    content = body["messages"][0]["content"]
    for view, box, png in _zooms(pack):
        content.extend([
            dict(type="text", text=f"Zoom of {view} at {box} in original 0..1000 coordinates. "
                 "Same view, use original coordinates for output."),
            dict(type="image", source=dict(type="base64", media_type="image/png", data=png)),
        ])
    body["system"] += "\n" + (lab.ROOT / "ordered.txt").read_text()
    body["system"] += """
Use one sentence for the brief. Keep names and reasons short. kind is the physical noun
(e.g. cabinet, side panel, door, fixed panel, internal shelf, pull-out shelf, rod, handle).
Use parent = enclosing element ID for a part, empty string for an independent whole,
? if ambiguous. Do not list one unit per view or treat a constituent panel as another body.
An opening or clearance modifies the host, it is not another unit. Do not infer a mechanism
from proportions alone. Use 'Front elevation' for both closed and interior elevations,
differentiate by content. Separate explicitly different materials or openings.
For measurements, list all M IDs exactly once. Group IDs only if element, role, status
and basis all agree. A group of equivalent usable readings is usable. Never list a primary ID again as its own duplicate. Never mark all
readings of one value duplicate. Name overall width, height and depth explicitly where known. Distinguish overall, section and component axes.
If a drawing explicitly splits a body into differently oriented sections, identify each
section and its members. An overall dimension refers to the whole, not just one section.
Keep basis empty for obvious assignments. For duplicates cite the primary ID, for exceptions
give a brief cue. Never sum repeats. Cite mixed units. No copies of input values or long captions.
Give production evidence only for identifiable surfaces and installations. Group equal finish
observations on the same physical region, keep distinct regions separate."""
    body["max_tokens"] = min(24000, max(8500, 6100 + 88 * len(pack["evidence"]["readings"])))
    return body


def prepare(client, scope, blob):
    start = perf_counter()
    authorize(client, scope)
    facts, card, stamp, event_id = _published(client, scope)
    with _original(blob) as path:
        (pack, meta), = detection_input.build(facts, [card], path, company=scope["company"], run=card["run_id"])
    meta["ocr_event_id"] = event_id
    body = request(pack, meta)
    return dict(scope=scope.copy(), stamp=stamp, pack=pack, meta=meta, body=body,
                signature=lab.snapshot_digest([scope, stamp, meta, body]), seconds=perf_counter() - start)


def compile_packet(path, pack, meta, raw, request_hash, *, projection_index=None):
    lab.require(lab.digest(path.read_bytes()) == meta["source_sha256"], "source changed")
    lab.validate(raw, pack["evidence"])
    analysis = offline_understanding.run(pack, meta, raw, source=path, projection_index=projection_index)
    return understanding_handoff._compile(pack, meta, raw, analysis, request_hash)


def resolve(path, pack, meta, raw, request_hash, *, projection_index=None):
    index = {} if projection_index is not None else None
    packet = compile_packet(path, pack, meta, raw, request_hash, projection_index=index)
    key = meta["object"]
    images = {key: {m["view"]: base64.b64decode(m["png"], validate=True) for m in pack["media"]}}
    projection.bind({key: packet}, images, [path])
    stages = pipeline.run({key: packet}, images=images)[key]
    if index:
        from .cross_card import bind
        projection_index.update(bind(index, packet))
    return dict(packet=packet, **stages)


def run_once(client, scope, blob, prepared):
    from agents import anthropic_adapter as adapter
    from db.repositories import insert_agent_usage_event

    start = perf_counter()
    authorize(client, scope)
    lab.require(scope == prepared["scope"], "selection changed")
    _, _, stamp, _ = _published(client, scope)
    pack, meta = prepared["pack"], prepared["meta"]
    # Consume before any network submission. Even a timeout cannot be retried by a rerun.
    body = prepared.pop("body")
    lab.require(lab.snapshot_digest([scope, stamp, meta, body]) == prepared["signature"]
                and lab.snapshot_digest(pack) == meta["package_sha256"]
                and lab.digest(blob) == meta["source_sha256"], "evidence changed")
    result = dict(cost=None, seconds=None, recorded=False, error=None)
    stage = "Anthropic request"
    try:
        provider = adapter.get_anthropic_client().with_options(max_retries=0, timeout=480)
        started = datetime.now(timezone.utc).isoformat()
        response = provider.messages.create(**body)
        stage = "Usage accounting"
        event = adapter.build_agent_usage_event(
            agent_name="estimation_labor91_preview", operation="labor91_understanding_preview",
            company_id=scope["company"], run_id=scope["run"], file_name=scope["file"],
            object_id=scope["item"], object_name=scope["name"], model=body["model"],
            prompt_version=pipeline.VERSION, response=response, started_at=started,
            finished_at=datetime.now(timezone.utc).isoformat(),
            request_diagnostics={"package_sha256": meta["package_sha256"], "preview_only": True})
        if event["input_tokens"] or event["output_tokens"]:
            result["cost"] = event["total_cost_usd"]
        stage = "Response validation"
        try:
            lab.require(response.stop_reason == "end_turn", "incomplete response")
            raw = lab.expand(json.loads(adapter.extract_text_from_claude_response(response)), pack["evidence"])
            stage = "Understanding, Front and Blocks"
            with _original(blob) as path:
                index = {}
                result["stages"] = resolve(path, pack, meta, raw, lab.snapshot_digest(body),
                                           projection_index=index)
                result["index"] = index
        except Exception:
            event["status"] = "failed"
            raise
        finally:
            try:
                insert_agent_usage_event(client, event)
                result["recorded"] = True
            except Exception:
                result["recorded"] = False
    except Exception as exc:
        result["error"] = f"{stage} failed ({type(exc).__name__}). No automatic retry."
    result["seconds"] = perf_counter() - start
    return result
