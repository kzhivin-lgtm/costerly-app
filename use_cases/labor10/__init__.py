"""Labor 10 resolution shared by the staging worker and offline replay."""
from base64 import b64decode
from functools import partial

from use_cases.labor9 import lab, runtime92
from .resolution import preliminary, finalize, needs_geometry, close_draft
from use_cases.labor9.labor91 import geometry, pipeline

VERSION = runtime92.VERSION


def _stages(packets, images, readings, batch, *, workers, diagnostics=None):
    drafts = {oid: preliminary(packet) for oid, packet in packets.items()}
    if diagnostics:
        diagnostics.checkpoint("Front + Blocks")
    targets = {oid for oid, draft in drafts.items() if needs_geometry(draft)}
    if targets:
        # Classification uses all siblings. Only affected objects need a trial geometry.
        initial = pipeline.run(drafts, images=images, readings=readings, workers=workers)
        if diagnostics:
            diagnostics.checkpoint("Geometry + Resolution")
    final = {}
    for oid, draft in drafts.items():
        if oid not in targets:
            final[oid] = close_draft(draft)
            continue
        stage = dict(initial[oid], packet=draft)
        _, measured = geometry.resolve(stage, images[oid])
        final[oid] = finalize(draft, stage, measured, readings[oid], batch[oid]["native"], images[oid],
                              batch[oid]["pack"])
    # The document classifier and independent observations must see a consistent
    # revision. No inference in this second pass, no new or edited provider rows.
    if diagnostics and targets:
        diagnostics.checkpoint("Final Front + Blocks")
    stages = pipeline.run(final, images=images, readings=readings, workers=workers)
    if diagnostics:
        diagnostics.checkpoint("Geometry + Parts")
    return final, stages


def _scope(entry, oid, company, *, document):
    """Carry the caller's identity into cross-card reconciliation."""
    scope = dict(entry.get("scope", {}))
    expected = dict(company=company, run=entry["meta"]["run"], item=oid,
                    quantity=entry["pack"]["evidence"]["quantity"])
    lab.require(all(scope.get(key, value) == value for key, value in expected.items()),
                "foreign replay scope")
    if document:
        lab.require(bool(scope.get("user")) and bool(entry["meta"].get("ocr_event_id")),
                    "missing document identity")
    return {**scope, **expected}


def _coverage_questions(packet, item):
    """A linked element can still contain an unverified installation or route."""
    parts = {r["part_id"]: r for r in item["parts"]}
    for eid, link in item["element_links"].items():
        if link["status"] != "linked":
            continue
        rows = [parts[k] for k in link["part_ids"]]
        instances = item.get("feature_instances", {}).get(eid, [])
        panels = {r.get("instance_ref") for r in rows if r["role"] == "mirror_mounting_panel"}
        mirrors = {r.get("instance_ref") for r in rows if r["role"] == "mirror_glass"}
        for slot in instances:
            if (slot["kind"] == "mirror" and len(slot["owners"]) == 1 and
                    slot["ref"] in mirrors - panels):
                yield dict(element=eid, reason="mirror_backing_unconfirmed",
                           refs=[slot["ref"]], owners=slot["owners"])
        # A plan can repeat an elevation or show a different path. Do not
        # multiply header lengths until that correspondence is established.
        runs = [r["dimensions"]["length"] for r in rows if r["role"] == "led_strip_run"
                and not r.get("instance_ref")]
        if not runs or not all(d.get("basis") == "construction_assumption" for d in runs):
            continue
        elem = packet["elements"][eid]
        captions = {c["view"] for c in elem["evidence"].get("captions", [])}
        refs = {ref for d in runs for ref in d["refs"]}
        for key in elem["observations"]:
            obs = packet["observations"][key]
            view = obs["view"]
            if (captions and view not in captions and view not in refs and key not in refs
                    and packet["views"][view]["projection"] == "Top view"
                    and obs.get("relation") == "uncertain" and not obs.get("repeat_of_view")):
                yield dict(element=eid, reason="lighting_path_unconfirmed", view=view, refs=[key])


def validate_document(inputs, entries, company):
    """Check the frozen roster and its Detection identity on both entry points."""
    by_id = {row["input_payload"]["object"]["object_id"]: row["input_payload"] for row in inputs}
    lab.require(set(entries) == set(by_id) and len(inputs) == len(entries) and
                len({entry["meta"]["run"] for entry in entries.values()}) == 1,
                "mixed or missing items")
    for oid, entry in entries.items():
        entry["scope"] = _scope(entry, oid, company, document=len(entries)>1)
    if len(entries) > 1:
        lab.require(len({e["scope"]["user"] for e in entries.values()}) == 1 and
                    len({runtime92.document_blocks.generation(e) for e in entries.values()}) == 1,
                    "mixed Detection revisions")
    for oid, entry in entries.items():
        pack, meta = entry["pack"], entry["meta"]
        lab.require(meta["company"] == company and meta["object"] == oid and
                    meta["package_sha256"] == entry["front_ai"]["package"], "foreign evidence")
        payload = by_id[oid]
        lab.require(payload["run_id"]==meta["run"] and payload["company_id"]==company and
                    payload["object"]["quantity"]==pack["evidence"]["quantity"],"foreign input")


def resolve_compiled(pdf, inputs, entries, compiled, images, company, previous=None, *, diagnostics=None):
    """Resolve one frozen document, including a locally recompiled Review edit."""
    records = runtime92._resolve(pdf, inputs, entries, compiled, images, company, previous,
                                 staged_resolution=partial(_stages, diagnostics=diagnostics))
    for oid, entry in entries.items():
        if previous and records[oid] is previous[oid]:
            continue
        item = records[oid][1]["objects"][oid]
        stages = entry["result"]["stages"]
        questions = list(stages["packet"]["resolution"]["questions"])
        questions.extend(_coverage_questions(stages["packet"], item))
        for r in item["labor95_front"]["observations"]:
            if r["status"]=="pending":
                questions.append(dict(front=r["index"], view=r["view"], reason=r["reason"]))
        for index in item["production_check"]["pending"]:
            r=item["production_check"]["observations"][index]
            questions.append(dict(production=index, view=r["view"], element=r["element"],
                                  reason="production_binding_pending"))
        packet = stages["packet"]
        item["labor10_resolution"] = dict(phase=packet["resolution"]["phase"],
            preliminary=packet["resolution"]["preliminary"], final=packet["sha256"],
            questions=questions)
    return records


def resolve_to_parts(pdf, inputs, batch, company):
    """Consume pinned packages and saved answers, never an API client or a price plan."""
    entries = {oid: dict(entry) for oid, entry in batch.items()}
    validate_document(inputs, entries, company)
    compiled, images = {}, {}
    for oid, entry in entries.items():
        pack, meta = entry["pack"], entry["meta"]
        compiled[oid] = runtime92._compile(pdf, entry, entry["answer"], entry["request_hash"])
        images[oid] = {m["view"]:b64decode(m["png"], validate=True)
                       for m in pack["media"]}
        entry["native"] = runtime92.front_ai.planes(pdf, pack, meta)
    records = resolve_compiled(pdf, inputs, entries, compiled, images, company)
    results = {}
    for oid,entry in entries.items():
        item = records[oid][1]["objects"][oid]
        stages = entry["result"]["stages"]
        questions = item["labor10_resolution"]["questions"]
        results[oid]=dict(version=VERSION, stages=stages, item=item, questions=questions)
    return results
