"""Staging-only document runner behind the existing durable estimate worker."""
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from . import group_review as review, artifacts, front_ai
from math import isfinite

from use_cases.estimation_progress import report_estimation_stage
from . import PILOT_VERSION, cross_card, detection_input, document_blocks, lab, plan_sections, preview, preview_enabled
from .labor91 import document, parts_check, projection

VERSION = PILOT_VERSION


def _cards(inputs, company, run, registry, digest):
    lab.require(preview_enabled() and registry and inputs, "Labor 11 needs staging and published evidence")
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
        return lab.expand(raw, evidence)
    return invoke("labor93_understanding:"+oid, body, validate)


def _read_item(invoke, oid, entry, context):
    """Keep items concurrent. The only dependency is Front before its own Understanding."""
    pack, meta = entry["pack"], entry["meta"]
    front = front_ai.read(invoke, oid, pack, meta, entry["native"])
    body = preview.request(pack, meta, front=front, context=context)
    raw = _understand(invoke, oid, body, pack["evidence"])
    return front, raw, lab.snapshot_digest(body)


def _compile(pdf, entry, raw, signature):
    index = {}
    packet = preview.compile_packet(pdf, entry["pack"], entry["meta"], raw, signature,
                                    projection_index=index)
    return packet, cross_card.bind(index,packet) if index else {}


def _resolve(pdf, inputs, batch, compiled, images, company, previous=None, *, staged_resolution):
    packets = {oid: deepcopy(pair[0]) for oid,pair in compiled.items()}
    projection.bind(packets,images,[pdf],prepared={k:e["native"] for k,e in batch.items()})
    readings = {k:e["front_ai"] for k,e in batch.items()}
    packets, stages = staged_resolution(packets, images, readings, batch, workers=WORKERS)
    for oid, result in stages.items():
        index = compiled[oid][1]
        if index:
            # Rebuild participation from the final roles, not just the revision stamp.
            index = cross_card.bind(dict(index), packets[oid])
        batch[oid]["result"] = dict(index=index, stages=dict(result,packet=packets[oid]))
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
        geometry, bill, item, _ = parts_check.prepare_item(
            resolved,images[oid],company_id=company,input_row=row,
            shelf_section=batch[oid].get("shelf_section"))
        item["objects"][oid]["labor92_source"] = dict(package=packets[oid]["source"]["package"],
                                                      links=resolved["blocks"].get("document",{}))
        item["_accepted"] = artifacts.accepted(geometry,bill,resolved["front"],packets[oid],oid)
        item["objects"][oid]["geometry_review"] = item["_accepted"]["risks"]
        records[oid] = signature, item, row
    return records


def _review(invoke, number, ids, batch, images, raw, objects):
    body, witnesses = review.request(ids,batch,images,raw,objects)
    return invoke(f"labor93_review:{number}",body,lambda r: review.partition(r,witnesses))


def _protected_inventory(obj):
    """Compare physical quantities and bindings independently of Parts row order."""
    result = Counter()
    def stable(value):
        if isinstance(value,dict):
            return tuple(sorted((k,stable(v)) for k,v in value.items()))
        if isinstance(value,list):
            return tuple(sorted(map(stable,value),key=repr))
        return value
    items = {}
    for p in obj["parts"]:
        if not isinstance(p,dict):
            result["legacy",p] += 1
            continue
        key = tuple(p.get(k) for k in ("owner_id","block_id","element_id","instance_ref",
                                      "field_id","front_observation","role"))
        q = p.get("quantity") or 0
        items[p["part_id"]] = key
        binding = key
        if p.get("field_id") and p.get("role") in ("unresolved_front","door_front","fixed_panel",
                                                      "lift_up_front","drawer_front"):
            binding = key[:-1]
            result["face",binding] += q
        if p.get("role")!="unresolved_front" or not p.get("field_id"):
            result["part",key] += q
        for attr in ("material_note","visual_stock","source_requirement_ids","manufacturing_requirements"):
            if p.get(attr):
                result[attr,binding,stable(p[attr])] += q
        for axis,d in p.get("dimensions",{}).items():
            if d.get("mm") and d.get("basis") in ("printed_dimension","derived_dimension","ocr_material_note"):
                result["dimension",binding,axis,d["mm"]] += q
    for name,rows in (("element",obj.get("element_links",{}).items()),
                      ("front",((r["index"],r) for r in obj.get("labor95_front",{}).get("observations",())))):
        for ref,row in rows:
            for pid in row.get("part_ids",[]):
                if pid in items and items[pid][-1]!="unresolved_front":
                    result[name,ref,items[pid]] += 1
    return result


def _settle_changes(resolve,compiled,changes,records,checks):
    """Reconcile once normally. Isolate failing edits locally, never re-query a model."""
    candidate = {**compiled,**changes}
    try:
        updated = resolve(candidate,records)
        lab.require(updated.keys()==records.keys(),"review changed item inventory")
        for oid,(_,item,_) in updated.items():
            before = records[oid][1]["objects"][oid]
            revised = item["objects"][oid]
            lab.require(not before["parts"] or revised["parts"],"review removed all parts")
            def covered(obj):
                return {r["index"] for r in obj.get("labor95_front",{}).get("observations",[]) if r.get("part_ids")}
            lab.require(covered(before)<=covered(revised),"review lost independently located component")
            def linked(obj):
                return {k for k,r in obj.get("element_links",{}).items() if r["part_ids"]}
            lab.require(linked(before)<=linked(revised),"review lost linked element")
            lab.require(not before["composition_check"]["complete"]
                        or revised["composition_check"]["complete"],"review lost components")
            if before==revised:
                continue
            missing = _protected_inventory(before)-_protected_inventory(revised)
            if missing:
                raise ValueError("review lost "+next(iter(missing))[0])
            def gaps(obj):
                return Counter(tuple(lab.snapshot_digest(g.get(k)) for k in ("reason","field","element","observation","block",
                                                                             "role","source","ref"))
                               for g in obj["composition_check"].get("gaps",()))
            lab.require(not gaps(revised)-gaps(before),"review introduced new gaps")
    except (KeyError, ValueError, TypeError, IndexError, StopIteration, ArithmeticError) as exc:
        if len(changes)==1:
            oid, = changes
            checks[oid].update(pending=True,error=type(exc).__name__)
            if str(exc).startswith("review "):
                checks[oid]["reason"]=str(exc)[:120]
            return records
        # Preserve interactions across projections by checking each subset against
        # the full document, carrying forward only previously accepted changes.
        middle = len(changes)//2
        for ids in (list(changes)[:middle],list(changes)[middle:]):
            subset = {k:changes[k] for k in ids}
            records = _settle_changes(resolve,compiled,subset,records,checks)
            compiled = {**compiled,**{k:v for k,v in subset.items() if checks[k]["applied"]}}
        return records
    for oid in changes:
        checks[oid]["applied"] = True
    return updated


def build_report(*, pdf, registry, inputs, company, run, user, event_id, invoke, on_stage=None, output=None, diagnostics=None, review_requested=False):
    """Keep PDF access on this thread. Worker threads never read session state."""
    cards = _cards(inputs,company,run,registry,lab.digest(pdf.read_bytes()))
    batch, images, jobs, compiled = {}, {}, {}, {}
    report_estimation_stage(on_stage,"inputs_ready")
    context = detection_input.sheet_context(registry, list(cards.values()), pdf)
    pages = detection_input.selected_pages(registry, cards.values())
    plan_marks = plan_sections.marks(registry, pages)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        try:
            for oid,card in cards.items():
                for job in jobs:
                    if job.done() and job.exception() is not None:
                        job.result()
                (pack,meta), = detection_input.build(registry,[card],pdf,company=company,run=run)
                meta["ocr_event_id"] = event_id
                images[oid] = {m["view"]:base64.b64decode(m["png"],validate=True) for m in pack["media"]}
                entry = dict(scope=dict(company=company, run=run, user=user, item=oid, quantity=card["quantity"]),
                             meta=meta, pack=pack, native=front_ai.planes(pdf,pack,meta), plan_marks=plan_marks)
                batch[oid] = entry
                jobs[pool.submit(_read_item,invoke,oid,entry,context)] = oid
            answers = {}
            for job in as_completed(jobs):
                oid = jobs[job]
                batch[oid]["front_ai"], answer, signature = job.result()
                answers[oid] = (answer, signature)
                compiled[oid] = _compile(pdf, batch[oid], answer, signature)
            compiled = {oid:compiled[oid] for oid in cards}
        finally:
            for job in jobs:
                job.cancel()
    report_estimation_stage(on_stage,"understanding_ready")
    # One named section on a fully selected sheet can size the shelves of
    # one observed interior, including a span specified only in the brief.
    for pg,section in detection_input.shelf_sections(registry,pages).items():
        owners = [b for b in batch.values() if any(
            r["role"]=="internal_shelf" and b["meta"]["crop_frames"][r["view"]]["page"]==pg
            for r in b["front_ai"]["observations"])]
        if len(owners)==1 and {m["page"] for m in owners[0]["pack"]["media"]}=={pg}:
            owners[0]["shelf_section"] = section
    from use_cases import labor10
    labor10.validate_document(inputs, batch, company)
    records = labor10.resolve_compiled(pdf, inputs, batch, compiled, images, company, diagnostics=diagnostics)
    report_estimation_stage(on_stage,"inventory_ready")
    objects = {k:item["objects"][k] for k,(_,item,_) in records.items()}
    checks, changes = {}, {}
    targets = {oid: entry for oid, entry in batch.items()
               if review_requested and review.needs_review(entry, objects[oid])}
    for oid,entry in targets.items():
        entry["review_views"]=review.focus_views(entry,objects[oid])
    groups = review.groups(targets) if targets else []
    for oid in batch.keys() - targets.keys():
        checks[oid] = dict(group=None, applied=False, pending=False,
                           skipped="no_open_checks" if review_requested else "not_requested")
    raw = {oid:answers[oid][0] for oid in targets}
    omissions = {oid:review.omissions(oid,ids,batch,images,raw) for ids in groups for oid in ids}
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        reviews = [pool.submit(_review,invoke,i,ids,batch,images,raw,objects)
                   for i,ids in enumerate(groups,1)]
        for number,(ids,job) in enumerate(zip(groups,reviews),1):
            try:
                edits = job.result()
            except (RuntimeError, ValueError, KeyError, TypeError, IndexError, StopIteration, OSError) as exc:
                for oid in ids:
                    checks[oid] = dict(group=number,pending=True,error=type(exc).__name__,
                                       cost_unknown=getattr(exc,"usage_unavailable",True))
                continue
            for oid in ids:
                result = edits[oid]
                own = result["proposed"]
                checks[oid] = dict(result, group=number, applied=False,
                                   pending=bool(result["rejected"] or result.get("unassigned")
                                                or any(m["kind"]=="issue" for m in own)))
                fixed, accepted = raw[oid], []
                for edit in own:
                    if edit["kind"]=="issue":
                        continue
                    try:
                        fixed = review.apply(fixed, batch[oid]["pack"]["evidence"], [edit])
                    except (KeyError, ValueError, TypeError, IndexError, StopIteration) as exc:
                        result["rejected"].append(dict(target=edit["target"],reason=str(exc)[:160]))
                        checks[oid]["pending"] = True
                    else:
                        accepted.append(edit)
                if accepted:
                    checks[oid]["accepted"] = accepted
                    try:
                        changes[oid] = _compile(pdf,batch[oid],fixed,lab.snapshot_digest([answers[oid][1],accepted]))
                    except (KeyError, ValueError, TypeError, IndexError, StopIteration, ArithmeticError) as exc:
                        checks[oid].update(pending=True,error=type(exc).__name__)
    if changes:
        def resolve_changes(candidate, previous):
            return labor10.resolve_compiled(pdf, inputs, batch, candidate, images, company, previous,
                                            diagnostics=diagnostics)
        records = _settle_changes(resolve_changes,compiled,changes,records,checks)
    for oid,(_,item,_) in records.items():
        obj = item["objects"][oid]
        omitted = omissions.get(oid, [])
        if obj["labor95_front"].get("cost_unknown"):
            checks[oid]["cost_unknown"] = True
        if (omitted or obj["labor10_resolution"]["questions"] or not obj["composition_check"]["complete"]
                or obj["production_check"]["pending"] or obj["labor95_front"]["pending"]):
            if review_requested and checks[oid].get("skipped"):
                checks[oid]["skipped"]="no_actionable_conflict"
            checks[oid].update(pending=True,omitted=omitted)
        obj["labor93_review"] = checks[oid]
    report, _ = document.combine([(item,row) for _,item,row in records.values()],
                                 object_order=list(cards), company_id=company)
    for key in ("local_replay","provider_calls","overlay_revision"):
        report.pop(key,None)
    report.update(estimation_version=VERSION,enforce_material_constraints=True,review_groups=groups)
    from use_cases.cycle_facts.registry import record_calculation
    report["cycle_facts"] = record_calculation({"revision":0, **registry}, dict(objects={
        oid:dict(blocks=item["_accepted"]["blocks"]) for oid,(_,item,_) in records.items()}))
    for sheet in report["sheets"]:
        owners = [k for k,b in batch.items() if any(r["page"]==sheet["page"]
                  for r in b["meta"]["crop_frames"].values())]
        if owners and all(not checks[k]["pending"] for k in owners):
            sheet["status"] = "reviewed"
    if (report["sheets"] and all(s.get("status")=="reviewed" for s in report["sheets"])
            and not report["unassigned_source_findings"] and not any(
                o["inventory_issues"] or not o["composition_check"]["complete"] for o in report["objects"].values())):
        report.update(source_coverage="reviewed",source_inventory_verified=True)
    if output is not None:
        try:
            artifacts.publish_inputs(records,batch,output)
        except (OSError,KeyError,ValueError,TypeError) as exc:
            report["overlay_error"] = type(exc).__name__
    report_estimation_stage(on_stage,"parts_ready")
    return report
