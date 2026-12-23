"""Calculation 13 entry point for the existing isolated estimate worker."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from use_cases.cycle_facts.registry import record_calculation, snapshot_digest
from use_cases.estimation_progress import report_estimation_stage
from use_cases.estimation_source_evidence import prepare

from . import VERSION, geometry, overlays, parts, router
from .members import common_bodies
from .requests import DESCRIPTION, FRONT, decode, request


def read(pack, invoke):
    from use_cases.estimation_parts_check_runtime import PartsCheckRequestError

    oid = pack["card"]["object_id"]
    warnings, unknown = [], False

    def call(stage, schema, body):
        nonlocal unknown
        try:
            return invoke(f"labor13_{stage}:{oid}", body, partial(decode, schema=schema))
        except PartsCheckRequestError as exc:
            warnings.append(f"{stage} unavailable ({exc.reason})")
            unknown |= exc.usage_unavailable

    doc = call("understanding", DESCRIPTION, request(pack))
    if doc is None:
        doc = dict(product="standard", **{k: [] for k in DESCRIPTION["properties"] if k != "product"})
    route = router.select(doc["product"], doc["members"])
    front = call("front", FRONT, request(pack, description=doc, route=route))
    return doc, route, front, warnings, unknown


def build_report(**kwargs):
    return physical_report(reader=read, version=VERSION, **kwargs)


def physical_report(*, reader, version, pdf, registry, inputs, company, run, user, event_id, invoke,
                 output=None, on_stage=None, diagnostics=None, detection_audit=None, prepare_drawings=None):
    packs = prepare(pdf, registry, inputs, company, run, detection_audit=detection_audit)
    if prepare_drawings:
        prepare_drawings(pdf, registry, packs)
    report_estimation_stage(on_stage, "inputs_ready")
    with ThreadPoolExecutor(max_workers=3) as pool:
        responses = dict(zip(packs, pool.map(partial(reader, invoke=invoke), packs.values())))
    report_estimation_stage(on_stage, "understanding_ready")
    bodies = common_bodies(packs, {oid: response[0] for oid, response in responses.items()})
    digest = snapshot_digest(registry)
    items, sources, pages, applications = {}, {}, {}, {}
    for oid, (doc, route, front, warnings, unknown) in responses.items():
        pack = packs[oid]
        observations = front["observations"] if front else []
        # An interpreted inventory already binds the authoritative Front rows to their placements.
        additions = [] if "interpretation" in doc else observations
        solved = geometry.solve(doc, additions, route, pack, bodies[oid])
        solved["gaps"].extend(dict(element="", reason=w) for w in warnings)
        item = items[oid] = parts.issue(solved, doc)
        item.update(physical_inventory=doc, front_observations=observations, route=route,
                    front_status="unavailable" if front is None else "observed" if observations else "empty",
                    cost_unknown=unknown, preparation_warnings=warnings)
        item["preparation_evidence"].update(frames=pack["frames"], mapping=pack["mapping"],
                                            context_pages=list(pack["contexts"]))
        card = pack["card"]
        sources[oid] = dict(input_id=card["input_id"], audit=digest, version=version, quantity=card["quantity"])
        groups = {}
        for p in item["parts"]:
            groups.setdefault(p["block_id"], []).append(p)
        applications[oid] = dict(blocks=[dict(block_id=k, parts=v) for k, v in groups.items()])
        for frame in pack["frames"].values():
            pages.setdefault(frame["page"], set()).add(oid)
    report_estimation_stage(on_stage, "inventory_ready")

    def coverage(ids):
        return "reviewed" if all(items[k]["composition_check"]["complete"] for k in ids) else "gaps_found"

    report = dict(stage="Parts Check", scope="checked_object_inventory", estimation_version=version,
                  company_id=company, run_id=run, detection_event_id=event_id, estimate_id="local-" + digest[:20],
                  source_pdf_sha256=registry["source_sha256"], source_audit_sha256=digest,
                  input_ids=[row["input_id"] for row in inputs], item_sources=sources, objects=items,
                  source_coverage=coverage(items), source_inventory_verified=coverage(items) == "reviewed",
                  enforce_material_constraints=True, unassigned_source_findings=[], review_groups=[],
                  sheets=[dict(page=p, status=coverage(ids)) for p, ids in sorted(pages.items())],
                  cycle_facts=record_calculation({"revision": 0, **registry}, dict(objects=applications)))
    if output:
        try:
            overlays.write(output, packs, items)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            report["overlay_error"] = type(exc).__name__
    report_estimation_stage(on_stage, "parts_ready")
    return report
