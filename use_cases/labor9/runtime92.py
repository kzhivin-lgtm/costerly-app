"""Staging-only document runner behind the existing durable estimate worker."""
import base64
from math import isfinite

from use_cases.estimation_progress import report_estimation_stage
from . import cross_card, detection_input, document_blocks, lab, preview, preview_enabled
from .labor91 import document, parts_check, pipeline, projection

VERSION = "labor9.2"


def _cards(inputs, company, run, registry, digest):
    lab.require(preview_enabled() and registry and inputs, "Labor 9.2 needs staging and published evidence")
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


def build_report(*, pdf, registry, inputs, company, run, user, event_id, invoke, on_stage=None):
    """One bounded request per accepted item. Bind projections across the complete file before Parts."""
    cards = _cards(inputs,company,run,registry,lab.digest(pdf.read_bytes()))
    packets, images, batch = {}, {}, {}
    report_estimation_stage(on_stage,"inputs_ready")
    for oid, card in cards.items():
        (pack,meta), = detection_input.build(registry,[card],pdf,company=company,run=run)
        meta["ocr_event_id"] = event_id
        body = preview.request(pack,meta)
        def validate(raw):
            lab.validate(raw,pack["evidence"])
            return raw
        raw = invoke("labor92_understanding:"+oid,body,validate)
        index = {}
        packet = preview.compile_packet(pdf,pack,meta,raw,lab.snapshot_digest(body),projection_index=index)
        packets[oid] = packet
        images[oid] = {m["view"]:base64.b64decode(m["png"],validate=True) for m in pack["media"]}
        batch[oid] = dict(scope=dict(company=company,run=run,user=user,item=oid,quantity=card["quantity"]),
                          meta=meta,pack=pack,result=dict(index=cross_card.bind(index,packet) if index else {}))
    report_estimation_stage(on_stage,"understanding_ready")
    projection.bind(packets,images,[pdf])
    stages = pipeline.run(packets,images=images)
    for oid, result in stages.items():
        batch[oid]["result"]["stages"] = dict(result,packet=packets[oid])
    combined = document_blocks.reconcile(batch)
    report_estimation_stage(on_stage,"inventory_ready")
    records = []
    for row in inputs:
        oid = row["input_payload"]["object"]["object_id"]
        resolved = combined.get(oid,batch[oid]["result"])["stages"]
        _, _, item, _ = parts_check.prepare_item(resolved,images[oid],company_id=company,input_row=row)
        obj = item["objects"][oid]
        obj["labor92_source"] = dict(package=packets[oid]["source"]["package"],
                                     links=resolved["blocks"].get("document",{}))
        records.append((item,row))
    report, _ = document.combine(records, object_order=list(cards), company_id=company)
    for key in ("local_replay","provider_calls","overlay_revision"):
        report.pop(key,None)
    report.update(estimation_version=VERSION,enforce_material_constraints=True)
    report_estimation_stage(on_stage,"parts_ready")
    return report
