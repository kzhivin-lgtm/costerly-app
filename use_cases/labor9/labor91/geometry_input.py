"""Join validated Labor 9.1 measurements to the actual Front and Blocks decisions."""
from copy import deepcopy

from ..lab import require, snapshot_digest
from . import pipeline


def _verify(stage):
    require(snapshot_digest({k: v for k, v in stage.items() if k != "sha256"}) == stage["sha256"],
            "modified Labor 9.1 stage")


def _ownership(front, blocks):
    owners = {}
    for bid, block in blocks["blocks"].items():
        fields = block["field_refs"]
        require(set(fields) == set(blocks["operations"][bid]), "inconsistent block operations")
        for fid in fields:
            require(fid not in owners, "duplicate field ownership")
            owners[fid] = bid
    for fid in blocks["unassigned_fields"]:
        require(fid not in owners, "assigned field also pending")
        owners[fid] = None
    require(owners.keys() == front["fields"].keys(), "field loss or foreign field")
    return owners


def build(stages):
    """One source item, one field inventory. Views and counts are references, never extra units."""
    packet, u, f, b = (stages[k] for k in ("packet", "understanding", "front", "blocks"))
    for stage in (f, b):
        _verify(stage)
    require(f["input"] == b["input"] == u["sha256"] and b["front"] == f["sha256"],
            "mixed Labor 9.1 stages")
    data = pipeline.prepare(packet, u, "geometry")
    require(u["source"] == data["source"], "mixed source items")
    owners = _ownership(f, b)
    fields = {}
    for fid, bid in owners.items():
        field = f["fields"][fid]
        require(field["view"] in data["views"], "unknown field view")
        fields[fid] = dict(block=bid, evidence=field, classification=f["classification"][fid],
                           placement=f["placements"].get(fid), layer=f["layers"].get(fid),
                           relationship=f["separation"]["fields"].get(fid))

    # A later visual decision replaces the working choice, keeping its old basis for review.
    require(b["assumption_updates"] == f["assumption_updates"], "divergent assumptions")
    for key, change in b["assumption_updates"].items():
        if key not in data["assumptions"]:
            continue
        prior = data["assumptions"][key]
        require(change["status"] == "assumed" and change.get("alternative") == prior["working"],
                "stale assumption revision")
        data["assumptions"][key] = dict(change, target=key, prior=prior,
                                       affects=prior["affects"], unit=prior["unit"])
        data["working_values"][key] = change["working"]

    if "independent" in f:
        if f["independent"].get("panel_contours"):
            data["panel_contours"] = f["independent"]["panel_contours"]
        assignments = {}
        for bid,block in b["blocks"].items():
            for ref in block.get("component_refs",()):
                require(ref not in assignments,"duplicate Front component ownership")
                assignments[ref] = bid
        data["front_components"] = [dict(r,block=assignments.get(r["index"]))
                                    for r in f["independent"]["observations"] if r["status"]=="component"]
        labels = {r["index"]: r["label"] for r in f["independent"]["observations"] if r.get("label")}
        for item in fields.values():
            for src in item["evidence"].get("sources", ()):
                if src[0]=="front_ai" and src[1] in labels:
                    item["inline_label"] = labels[src[1]]
        for r in f["independent"]["observations"]:
            if (r.get("reason")=="scope_or_owner" and r.get("contour")
                    and r.get("layer")=="Exterior" and r.get("role")=="door"):
                data.setdefault("unassigned_faces",{}).setdefault(r["view"],[]).append(r["box"])
    data.update(front_sha256=f["sha256"], blocks_sha256=b["sha256"], fields=fields,
                frames=f["frames"], view_roles=f["view_roles"], view_content=f["view_content"],
                repeated_views=f["repeated_views"], details=f["details"], contents=f["contents"],
                front_pending=f["pending"], block_pending=b["pending"], coverage_gaps=f["coverage_gaps"])
    for key in ("blocks", "detail_links", "feature_links", "overlaps", "interfaces",
                "unassigned_fields", "scope_coverage", "assumed_scope", "transfer", "item_zones"):
        data[key] = b[key]
    if assembly := b.get("document",{}).get("assembly"):
        data["assembly"] = assembly
    data["content_links"] = b["contents"]
    data["interior_observations"] = f.get("separation",{}).get("observations",[])
    data["overlap_evidence"] = f["overlaps"]
    if (data["assumptions"] or data["unassigned_fields"] or data["front_pending"]
            or data["block_pending"] or data["coverage_gaps"] or any(
                row["classification"]["role_status"] == "assumed" for row in fields.values())):
        data["readiness"] = "ready_with_assumptions"
    return deepcopy(dict(data, sha256=snapshot_digest(data)))
