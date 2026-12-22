"""Labor 12. File Review -> Front -> Understanding -> physical parts."""
import json
from concurrent.futures import ThreadPoolExecutor
from math import isfinite

from use_cases.cycle_facts.registry import record_calculation, snapshot_digest
from use_cases.estimation_progress import report_estimation_stage
from use_cases.estimation_source_images import overlay_box as _box
from . import VERSION
from .evidence import prepare
from .inventory import inventory
from .requests import FRONT, INVENTORY, locate_front, request


def decode(value, schema):
    """Check wire shape only. A new physical kind is still a supply member."""
    kind = schema["type"]
    if kind == "object" and isinstance(value, dict):
        for key, sub in schema["properties"].items():
            decode(value[key], sub)
    elif kind == "array" and isinstance(value, list):
        for item in value:
            decode(item, schema["items"])
    elif kind == "number" and type(value) in (float, int) and isfinite(value):
        pass
    elif type(value) is not {"string":str,"integer":int}.get(kind):
        raise ValueError(f"Expected {kind}")
    return value


def read(pack, invoke):
    from use_cases.estimation_parts_check_runtime import PartsCheckRequestError

    oid = pack["card"]["object_id"]
    warnings, cost_unknown = [], False
    try:
        rows = invoke("labor12_front:"+oid, request(pack), lambda x:decode(x, FRONT))["observations"]
        front = locate_front(pack, rows)
    except PartsCheckRequestError as exc:
        front = []
        warnings.append(f"Front unavailable ({exc.reason})")
        cost_unknown = exc.usage_unavailable
    try:
        raw = invoke("labor12_understanding:"+oid, request(pack,front), lambda x:decode(x, INVENTORY))
    except PartsCheckRequestError as exc:
        raw = dict(elements=[],context=[],shared=[],issues=[f"Understanding unavailable ({exc.reason})"])
        cost_unknown |= exc.usage_unavailable
    return front, raw, warnings, cost_unknown


def shared_cases(packs, answers):
    """One explicit common shell per set of cards. Neither page nor size proves identity."""
    links = {oid:{} for oid in packs}
    for oid,(_,raw,warnings,_) in zip(packs, answers):
        for share in raw["shared"]:
            group = {oid,*share["cards"]}
            if len(group) < 2 or not group <= packs.keys():
                warnings.append("Unknown shared case participants")
                continue
            members = {}
            for card,(_,data,_,_) in zip(packs,answers):
                if card in group:
                    cases = [e for e in data["elements"] if e["kind"]=="case" and not e["parent"]]
                    if len(cases)==1:
                        members[card] = cases[0]
            if members.keys()!=group or members[oid]["ref"]!=share["ref"]:
                warnings.append("Ambiguous shared case. Kept supplies separate.")
                continue
            owner = next(iter(members))
            quantities = {packs[k]["card"]["quantity"] * e["quantity"] for k,e in members.items()}
            if len(quantities)!=1 or any(links[k] and links[k][e["ref"]]["owner"]!=owner for k,e in members.items()):
                warnings.append("Conflicting shared case counts or owners. Check common supply.")
                continue
            # Explicit shell members replace defaults once, including when only a
            # return view specifies them. Contents stay local to their original card.
            shell = {}
            for card,(_,data,_,_) in zip(packs,answers):
                if card in members:
                    for child in data["elements"]:
                        if (child["parent"]==members[card]["ref"]
                                and child["kind"] in ("side","top","bottom","back","divider","mount")):
                            shell.setdefault(child["kind"],card)
            suspended = any("wall_hung" in m.get("features",[]) for m in members.values())
            for k,e in members.items():
                links[k][e["ref"]] = dict(owner=owner,explicit=shell,wall_hung=suspended)
    return links


def overlays(output, packs, objects):
    result = dict(objects={},islands={},understanding={})
    views = []
    for oid, pack in packs.items():
        faces, blocks = [], []
        for vid, region in pack["frames"].items():
            w,h = region["source_size"]
            a,b,c,d = region["frame"]
            view = dict(object_id=oid,view_id=vid,page=region["page"],candidates=[],
                        bbox_normalized=[a/w,b/h,c/w,d/h],width=1100,height=round(1100*(d-b)/(c-a)))
            views.append(view)
            result["islands"][vid] = "Selected view"

            def position(row):
                if row["view"] == vid and len(row["box"]) == 4:
                    return _box(row["box"], dict(width=1000,height=1000),region,view)

            for i, obs in enumerate(objects[oid]["front_observations"]):
                if box := position(obs):
                    faces.append(dict(view_id=vid,bbox_px=box,role=obs["role"],candidate_id=f"F{i}"))
            for member in objects[oid]["physical_inventory"]["elements"]:
                if box := position(member):
                    blocks.append(dict(id=member["ref"],appearances=[dict(view_id=vid,bbox=box)]))
        result["understanding"][oid] = dict(name=pack["card"]["object_name"])
        result["objects"][oid] = dict(front=dict(faces=faces),planner=dict(blocks=blocks))
    geometry = output / "geometry"
    geometry.mkdir(parents=True,exist_ok=True)
    (geometry / "estimation-offline-all-islands-evidence.json").write_text(
        json.dumps(dict(documents=dict(document=views))))
    (output / "result.json").write_text(json.dumps(result))


def build_report(*, pdf, registry, inputs, company, run, user, event_id, invoke,
                 on_stage=None, output=None, diagnostics=None, detection_audit=None):
    packs = prepare(pdf,registry,inputs,company,run,detection_audit=detection_audit)
    report_estimation_stage(on_stage,"inputs_ready")
    with ThreadPoolExecutor(max_workers=3) as pool:
        answers = list(pool.map(lambda p:read(p, invoke), packs.values()))
    report_estimation_stage(on_stage,"understanding_ready")
    objects, sources, applications, pages = {}, {}, {}, {}
    digest = snapshot_digest(registry)
    common = shared_cases(packs,answers)
    for (oid,pack),(front,raw,warnings,unknown) in zip(packs.items(),answers):
        obj = objects[oid] = inventory(raw, front, pack, common[oid])
        card = pack["card"]
        obj.update(cost_unknown=unknown, preparation_warnings=warnings,
                   preparation_evidence=dict(frames=pack["frames"],mapping=pack["mapping"],
                                             context_pages=list(pack["contexts"]),
                                             status="ready" if len(obj["packing_units"])<=1 else "pending"),
                   inventory_issues=obj["composition_check"]["gaps"])
        if warnings:
            obj["status"] = "gaps_found"
            obj["composition_check"]["complete"] = False
            obj["inventory_issues"].extend(dict(element="",reason=reason) for reason in warnings)
        sources[oid] = dict(input_id=card["input_id"],audit=digest,version=VERSION,quantity=card["quantity"])
        applications[oid] = dict(blocks=[dict(block_id=b["id"], parts=[
            p for p in obj["parts"] if p["block_id"] == b["id"]]) for b in obj["blocks"]])
        for frame in pack["frames"].values():
            pages.setdefault(frame["page"],set()).add(oid)
    report_estimation_stage(on_stage,"inventory_ready")
    def complete(ids):
        return all(objects[oid]["composition_check"]["complete"] for oid in ids)
    report = dict(stage="Parts Check", scope="checked_object_inventory", estimation_version=VERSION,
                  company_id=company, run_id=run, detection_event_id=event_id, estimate_id="local-"+digest[:20],
                  source_pdf_sha256=registry["source_sha256"], source_audit_sha256=digest,
                  input_ids=[s["input_id"] for s in sources.values()],item_sources=sources,objects=objects,
                  source_coverage="reviewed" if complete(objects) else "gaps_found",
                  source_inventory_verified=complete(objects),enforce_material_constraints=True,
                  sheets=[dict(page=pg,status="reviewed" if complete(ids) else "gaps_found")
                          for pg,ids in sorted(pages.items())], unassigned_source_findings=[],review_groups=[],
                  cycle_facts=record_calculation({"revision":0,**registry},dict(objects=applications)))
    if output:
        try:
            overlays(output,packs,objects)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            report["overlay_error"] = type(exc).__name__
    report_estimation_stage(on_stage,"parts_ready")
    return report
