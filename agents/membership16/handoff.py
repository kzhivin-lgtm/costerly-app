"""Project confirmed 8.8 claims into the existing Registry interfaces, without re-grouping."""

from collections import defaultdict

from agents.detection_shared_sources import KEYS, VERSION
from agents.membership_decisions import Membership
from agents.membership_inventory import island_order

from .contract import CRITERIA


def assemble(payload, *, packet, catalog, diagnostics, assemblies=None):
    output = packet.compiler.compile_payload(payload, assemblies=assemblies)
    if "review_context" in diagnostics:
        for issue, detail in zip(output["review_required"], diagnostics.pop("review_context"), strict=True):
            issue.update(detail)
    diagnostics["output"] = output
    decisions = output["pair_decisions"]
    edges, links, notes, included = [], [], [], set()
    # A single technical drawing may have two independent owners. Only its scoped
    # projections may enter the unshared Registry graph. Keep the original ID in 8.8.
    projections = diagnostics["technical_regions"] = {}
    # Registry accepts only ordered page-local keys. Reserve derived keys beyond
    # the original roster, in source and spatial order independent of response order.
    projected_ids = {}
    last = defaultdict(int)
    for uid, group in catalog.items():
        page, number = island_order(uid, group["page_number"])
        last[page] = max(last[page], number)
    portions = [
        (v["source_id"], tuple(v["location"]["region"]), v)
        for item in output["items"]
        for v in item["technical_views"]
        if v["location"]
    ]
    for uid, region, view in sorted(portions):
        page = catalog[uid]["page_number"]
        last[page] += 1
        key = f"sheet-{page}-view-{last[page]}"
        projections[key] = view
        projected_ids[uid, region] = key
    for item in output["items"]:
        members = {}
        component = []
        for view in item["technical_views"]:
            uid = view["source_id"]
            key = uid
            if view["location"]:
                key = projected_ids[uid, tuple(view["location"]["region"])]
            members.setdefault(uid, key)
            component.append(key)
            included.add(key)
        if assemblies is not None:
            diagnostics.setdefault("item_components", []).append(sorted(component))
        anchor = next(iter(members.values()))
        for token in item["pair_refs"]:
            proof = decisions[token]
            a, b = proof["endpoints"]
            left, right = members[a], members[b]
            pa, pb = catalog[a]["page_number"], catalog[b]["page_number"]
            facts = [
                dict(
                    evidence_type=CRITERIA[c][0],
                    observation=proof["basis"],
                    source_fact_ids=["registry_view:" + k for k in (left, right)],
                    evidence_pages=sorted({pa, pb}),
                    source_ids=proof["refs"],
                )
                for c in proof["criteria"]
            ]
            edges.append(
                dict(
                    group_id_a=left,
                    group_id_b=right,
                    relationship="same_object_view",
                    page_a=pa,
                    page_b=pb,
                    same_page=pa == pb,
                    evidence_facts=facts,
                    pair_id=token,
                )
            )
        for slot in ("supporting_evidence", "annotations"):
            for claim in item[slot]:
                uid = claim["source_id"]
                target = members[claim["target_id"]] if "target_id" in claim else anchor
                basis = (
                    decisions[claim["pair_id"]]["basis"]
                    if "pair_id" in claim
                    else claim["basis"]
                )
                if slot == "annotations" or uid not in catalog:
                    notes.append(
                        dict(
                            annotation_id=uid,
                            view_ids=[target],
                            reason=basis,
                            disposition="applies",
                            scope=claim["scope"],
                            location=claim["location"],
                        )
                    )
                else:
                    links.append(
                        dict(
                            source=uid,
                            anchor=target,
                            witness=basis,
                            location=claim["location"],
                        )
                    )
    cross = {
        k: dict(verdict=d["verdict"], witness=d["basis"], response_status="answered")
        for k, d in decisions.items()
        if k.startswith("X")
    }
    islands = output["island_statuses"]
    pending = [
        k
        for k, v in {**islands, **output["note_statuses"]}.items()
        if v == "Need Review"
    ]
    coverage = dict(
        single_view_ids=output["single_view_ids"],
        issued_pairs=len(packet.pairs),
        answered_pairs=len(decisions),
        issued_islands=len(islands),
        statuses={k: v for k, v in islands.items() if v != "Need Review"},
        pending_islands=sum(k in islands for k in pending),
        pending_ids=pending,
        errors=[],
        complete=not output["review_required"],
        review_required=output["review_required"],
    )
    if assemblies is not None:
        coverage["pending_items"] = sorted({
            i for issue in output["review_required"] if issue.get("scope") == "item"
            for i in issue["item_ids"]
        })
        coverage["unmapped_observations"] = len(diagnostics.get("unmapped_observations", []))
        coverage["complete"] &= not coverage["unmapped_observations"]
    return Membership(edges, [], links, notes, included, cross, coverage)


def bind_review_objects(output, anchor_to_object_id, projections=None):
    """Bind provisional item IDs through their views, independently of Registry enumeration."""
    mapping = {}
    def address(view):
        return view["source_id"], tuple((view.get("location") or {}).get("region", ()))

    projected = {address(view): key for key, view in (projections or {}).items()}
    for item in output["items"]:
        ids = {anchor_to_object_id[projected.get(address(v), v["source_id"])] for v in item["technical_views"]}
        if len(ids) != 1:
            raise ValueError("Membership item spans multiple Registry objects")
        mapping[item["item_id"]] = ids.pop()
    for issue in output["review_required"]:
        issue["object_ids"] = sorted({mapping[i] for i in issue["item_ids"]})
    return sorted({o for issue in output["review_required"] if issue["scope"] == "item"
                   for o in issue["object_ids"]})


def registry_views(groups, included, projections):
    """Extend the post-Membership frame only. Preserve the frozen 6.x / 7.x inventory."""
    extras = []
    for g in groups:
        uid = g["group_id"]
        if uid in included:
            extras.append(
                dict(g, role="Product View", evidence_class="object_evidence")
            )
        for key, view in projections.items():
            if view["source_id"] == uid:
                box = dict(zip(KEYS, view["location"]["page_box"], strict=True))
                extras.append(
                    dict(
                        g,
                        group_id=key,
                        role="Product View",
                        evidence_class="object_evidence",
                        bbox=box,
                        core_bbox=box,
                    )
                )
    if {g["group_id"] for g in extras} != included:
        raise ValueError("Missing technical view in Membership handoff")
    return extras


def source_zones(catalog, proposals):
    if not proposals:
        return None
    sources, rows = {}, []
    for claim in proposals:
        uid = claim["source"]
        source = sources[uid] = catalog[uid]
        location = claim["location"] or {}
        box = location.get("page_box")
        rows.append(
            dict(
                source_id=uid,
                anchor=claim["anchor"],
                mark="",
                witness=claim["witness"],
                role="reference",
                scope="region" if location else "whole_source",
                bbox=dict(zip(KEYS, box, strict=True)) if box else dict(source["bbox"]),
                **({"location": location} if location else {}),
            )
        )
    return dict(
        contract_version=VERSION,
        references_only=True,
        sources=sources,
        proposals=rows,
        anchor_marks=[],
        unresolved=[],
    )


def _inside_fragment(fact, bounds):
    box = fact.get("bbox")
    if not box or fact.get("coordinate_basis") == "unlocalized":
        return False
    left, top, right, bottom = bounds
    x, y, r, b = (box[k] for k in KEYS)
    return left <= (x + r) / 2 <= right and top <= (y + b) / 2 <= bottom


def annotation_bindings(annotations, proposals, registry, output, *, catalog, readings):
    """Resolve explicit owners, including cross-page claims and distinct note fragments."""
    owners = {
        uid: obj["object_id"]
        for obj in registry["objects"]
        for uid in obj["visual_group_ids"]
    }
    grouped = defaultdict(list)
    for row in proposals:
        grouped[row["annotation_id"]].append(row)
    # Embedded instructions can be part of a technical drawing rather than a
    # separate text island. Retain the original fact IDs and frame in both cases.
    embedded = []
    for uid in grouped.keys() - {a["annotation_id"] for a in annotations}:
        source = catalog[uid]
        embedded.append(
            dict(
                annotation_id=uid,
                page_number=source["page_number"],
                bbox=source["bbox"],
                description="Embedded annotation",
                administrative=False,
                source_facts=[r for r in readings if uid in r["island_ids"]],
            )
        )
    bindings = []
    for annotation in [
        *annotations,
        *sorted(embedded, key=lambda x: x["annotation_id"]),
    ]:
        uid = annotation["annotation_id"]
        if not grouped[uid]:
            bindings.append(
                {
                    **annotation,
                    "object_ids": [],
                    "reason": output["unrelated"].get(uid, "no_annotation_assignment"),
                }
            )
            continue
        fragments = {}
        for claim in grouped[uid]:
            loc = claim["location"] or {}
            key = (
                claim["scope"],
                tuple(loc.get("page_box", ())),
                loc.get("region") if "fact_ids" in loc else "",
            )
            if key not in fragments:
                fragment = {
                    **annotation,
                    "object_ids": [],
                    "reason": claim["reason"],
                    "scope": claim["scope"],
                }
                if loc:
                    fragment["location"] = loc
                    if "fact_ids" in loc:
                        fragment["source_facts"] = [
                            {**f, "text": loc["region"]}
                            for f in annotation["source_facts"]
                            if f["fact_id"] in loc["fact_ids"]
                        ]
                    else:
                        fragment["bbox"] = dict(zip(KEYS, loc["page_box"], strict=True))
                        fragment["source_facts"] = [
                            f
                            for f in annotation["source_facts"]
                            if _inside_fragment(f, loc["page_box"])
                        ]
                fragments[key] = fragment
            fragments[key]["object_ids"].append(owners[claim["view_ids"][0]])
        bindings.extend(fragments.values())
    return bindings
