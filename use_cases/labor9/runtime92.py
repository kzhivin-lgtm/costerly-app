"""Staging-only document runner behind the existing durable estimate worker."""
import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from . import group_review as review
from math import isfinite

from use_cases.estimation_progress import report_estimation_stage
from . import cross_card, detection_input, document_blocks, lab, preview, preview_enabled
from .labor91 import document, parts_check, pipeline, projection

VERSION = "labor9.3"


def _cards(inputs, company, run, registry, digest):
    lab.require(preview_enabled() and registry and inputs, "Labor 9.3 needs staging and published evidence")
    lab.validate_scope(registry, company_id=company, run_id=run, source_sha256=digest)
    cards, revisions = {}, set()
    for row in inputs:
        payload = row["input_payload"]
        ref = payload["evidence"]["cycle_facts_ref"]
        obj = payload["object"]
        key, quantity = obj["object_id"], obj["quantity"]
        lab.require(company == payload["company_id"] == ref["company_id"]
                    and run == payload["run_id"] == ref["run_id"]
                    and row.get("original_content_sha256",digest) == digest == ref["source_sha256"],
                    "foreign document input")
        lab.require(key and key not in cards and row["input_id"] and row["input_id"] not in revisions
                    and type(quantity) in (int,float) and isfinite(quantity) and quantity > 0,
                    "invalid object or revision")
        pages = obj["evidence_pages"]
        views = [v for page in pages for v in page["source_view_ids"]]
        lab.require(views and len(views) == len(set(views)), "incomplete view membership")
        revisions.add(row["input_id"])
        cards[key] = dict(company_id=company,run_id=run,object_id=key,object_name=obj["object_name"],
                          quantity=quantity,quantity_explicit=obj.get("quantity_explicit"),
                          evidence_page_refs=pages)
    views = {v["visual_group_id"]:v for v in registry["views"]}
    detection_input.validate_cards(views,cards.values(),company=company,run=run)
    return cards


WORKERS = 3


def _understand(invoke, oid, body, evidence):
    def validate(raw):
        lab.validate(raw, evidence)
        return raw
    return invoke("labor93_understanding:"+oid, body, validate)


def _compile(pdf, entry, raw, signature):
    index = {}
    packet = preview.compile_packet(pdf, entry["pack"], entry["meta"], raw, signature,
                                    projection_index=index)
    return packet, cross_card.bind(index,packet) if index else {}


def _resolve(pdf, inputs, batch, compiled, images, company, previous=None):
    packets = {oid: deepcopy(pair[0]) for oid,pair in compiled.items()}
    projection.bind(packets, images, [pdf])
    stages = pipeline.run(packets, images=images, workers=WORKERS)
    for oid, result in stages.items():
        batch[oid]["result"] = dict(index=compiled[oid][1], stages=dict(result,packet=packets[oid]))
    combined = document_blocks.reconcile(batch)
    records = {}
    for row in inputs:
        oid = row["input_payload"]["object"]["object_id"]
        resolved = combined.get(oid,batch[oid]["result"])["stages"]
        batch[oid]["result"]["stages"] = resolved
        signature = tuple(resolved[key]["sha256"] for key in ("packet","front","blocks"))
        if previous and previous[oid][0] == signature:
            records[oid] = previous[oid]
            continue
        _, _, item, _ = parts_check.prepare_item(resolved,images[oid],company_id=company,input_row=row)
        item["objects"][oid]["labor92_source"] = dict(package=packets[oid]["source"]["package"],
                                                      links=resolved["blocks"].get("document",{}))
        records[oid] = signature, item, row
    return records


def _review(invoke, number, ids, batch, images, raw, objects):
    body, witnesses = review.request(ids,batch,images,raw,objects)
    return invoke(f"labor93_review:{number}",body,lambda r: review.validate(r,witnesses))


def build_report(*, pdf, registry, inputs, company, run, user, event_id, invoke, on_stage=None):
    """Keep PDF access on this thread. Worker threads never read session state."""
    cards = _cards(inputs,company,run,registry,lab.digest(pdf.read_bytes()))
    batch, images, signatures, jobs, raw, compiled = {}, {}, {}, {}, {}, {}
    report_estimation_stage(on_stage,"inputs_ready")
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        try:
            for oid,card in cards.items():
                (pack,meta), = detection_input.build(registry,[card],pdf,company=company,run=run)
                meta["ocr_event_id"] = event_id
                body = preview.request(pack,meta)
                signatures[oid] = lab.snapshot_digest(body)
                jobs[oid] = pool.submit(_understand,invoke,oid,body,pack["evidence"])
                images[oid] = {m["view"]:base64.b64decode(m["png"],validate=True) for m in pack["media"]}
                batch[oid] = dict(scope=dict(company=company,run=run,user=user,item=oid,quantity=card["quantity"]),
                                  meta=meta,pack=pack)
            for oid, job in jobs.items():
                raw[oid] = job.result()
                compiled[oid] = _compile(pdf,batch[oid],raw[oid],signatures[oid])
        finally:
            for job in jobs.values():
                job.cancel()
    report_estimation_stage(on_stage,"understanding_ready")
    records = _resolve(pdf,inputs,batch,compiled,images,company)
    report_estimation_stage(on_stage,"inventory_ready")
    objects = {k:item["objects"][k] for k,(_,item,_) in records.items()}
    checks, changes = {}, {}
    groups = review.groups(batch)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        reviews = [pool.submit(_review,invoke,i,ids,batch,images,raw,objects)
                   for i,ids in enumerate(groups,1)]
        for number,(ids,job) in enumerate(zip(groups,reviews),1):
            try:
                edits = job.result()
            except (RuntimeError, ValueError, KeyError, TypeError, TimeoutError) as exc:
                for oid in ids:
                    checks[oid] = dict(group=number,pending=True,error=type(exc).__name__,
                                       cost_unknown=getattr(exc,"usage_unavailable",True))
                continue
            for oid in ids:
                own = [m for m in edits if m["object_id"]==oid]
                checks[oid] = dict(group=number,pending=any(m["kind"]=="issue" for m in own),
                                   proposed=own, applied=False)
                if not any(m["kind"]!="issue" for m in own):
                    continue
                try:
                    fixed = review.apply(raw[oid], batch[oid]["pack"]["evidence"], own)
                    changes[oid] = _compile(pdf,batch[oid],fixed,lab.snapshot_digest([signatures[oid],own]))
                except (KeyError, ValueError, TypeError, StopIteration) as exc:
                    checks[oid].update(pending=True,error=type(exc).__name__)
    if changes:
        try:
            updated = _resolve(pdf,inputs,batch,{**compiled,**changes},images,company,records)
            for oid,(_,item,_) in updated.items():
                lab.require(not objects[oid]["parts"] or item["objects"][oid]["parts"],
                            "review removed all parts")
        except (KeyError, ValueError, TypeError) as exc:
            for oid in changes:
                checks[oid].update(pending=True,error=type(exc).__name__)
        else:
            records = updated
            for oid in changes:
                checks[oid]["applied"] = True
    for oid,(_,item,_) in records.items():
        item["objects"][oid]["labor93_review"] = checks[oid]
    report, _ = document.combine([(item,row) for _,item,row in records.values()],
                                 object_order=list(cards), company_id=company)
    for key in ("local_replay","provider_calls","overlay_revision"):
        report.pop(key,None)
    report.update(estimation_version=VERSION,enforce_material_constraints=True,review_groups=groups)
    report_estimation_stage(on_stage,"parts_ready")
    return report
