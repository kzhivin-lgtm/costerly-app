"""Labor 10 candidate. Offline entry point, through Parts Check only."""
from base64 import b64decode

from use_cases.labor9 import lab, runtime92
from .resolution import preliminary, finalize
from use_cases.labor9.labor91 import geometry, pipeline

VERSION = "labor10"


def _stages(packets, images, readings, batch, *, workers):
    drafts = {oid: preliminary(packet) for oid, packet in packets.items()}
    initial = pipeline.run(drafts, images=images, readings=readings, workers=workers)
    final = {}
    for oid, draft in drafts.items():
        stage = dict(initial[oid], packet=draft)
        _, measured = geometry.resolve(stage, images[oid])
        final[oid] = finalize(draft, stage, measured, readings[oid], batch[oid]["native"], images[oid],
                              batch[oid]["pack"])
    # The document classifier and independent observations must see a consistent
    # revision. No inference in this second pass, no new or edited provider rows.
    return final, pipeline.run(final, images=images, readings=readings, workers=workers)


def resolve_to_parts(pdf, inputs, batch, company):
    """Consume pinned packages and saved answers, never an API client or a price plan."""
    entries = {oid: dict(entry) for oid, entry in batch.items()}
    by_id = {row["input_payload"]["object"]["object_id"]: row["input_payload"] for row in inputs}
    lab.require(set(entries) == set(by_id) and len(inputs) == len(entries) and
                len({entry["meta"]["run"] for entry in entries.values()}) == 1,
                "mixed or missing items")
    compiled, images = {}, {}
    for oid, entry in entries.items():
        pack, meta = entry["pack"], entry["meta"]
        lab.require(meta["company"] == company and meta["object"] == oid and
                    meta["package_sha256"] == entry["front_ai"]["package"], "foreign evidence")
        payload = by_id[oid]
        lab.require(payload["run_id"]==meta["run"] and payload["company_id"]==company and
                    payload["object"]["quantity"]==pack["evidence"]["quantity"],"foreign input")
        compiled[oid] = runtime92._compile(pdf, entry, entry["answer"], entry["request_hash"])
        images[oid] = {m["view"]:b64decode(m["png"], validate=True)
                       for m in pack["media"]}
        entry["native"] = runtime92.front_ai.planes(pdf, pack, meta)
        entry["scope"] = dict(company=company, run=meta["run"], item=oid,
                              quantity=pack["evidence"]["quantity"])
    records = runtime92._resolve(pdf, inputs, entries, compiled, images, company,
                                 staged_resolution=_stages)
    results = {}
    for oid,entry in entries.items():
        item = records[oid][1]["objects"][oid]
        stages = entry["result"]["stages"]
        questions = list(stages["packet"]["resolution"]["questions"])
        for r in item["labor95_front"]["observations"]:
            if r["status"]=="pending":
                questions.append(dict(front=r["index"], view=r["view"], reason=r["reason"]))
        for index in item["production_check"]["pending"]:
            r=item["production_check"]["observations"][index]
            questions.append(dict(production=index, view=r["view"], element=r["element"],
                                  reason="production_binding_pending"))
        results[oid]=dict(version=VERSION, stages=stages, item=item, questions=questions)
    return results
