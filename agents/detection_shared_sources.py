"""Product-specific regions of one locked drawing source, in Detection page pixels."""
from collections import defaultdict
import re
from math import isfinite

KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
VERSION = "detection_source_zones_v1"
PLAN_KINDS = frozenset({"plan_view", "location_plan", "architectural_plan", "floor_plan"})
TARGETS = ("outline", "leader_endpoint", "matching_projection", "label_only", "unresolved")


def valid_bounds(coords):
    return (isinstance(coords, list) and len(coords) == 4
            and all(type(v) is int and 0 <= v <= 1000 for v in coords)
            and coords[0] < coords[2] and coords[1] < coords[3])


def physical_target(row):
    coords = row.get("bounds")
    label = row.get("label_bounds")
    if not valid_bounds(coords) or row.get("target_basis") not in TARGETS[:3]:
        return False
    if valid_bounds(label):
        from agents.detection_view_coverage import overlap, area
        intersection = overlap(coords, label)
        if intersection >= .75 * area(coords) and intersection >= .60 * area(label):
            return False
    return True


def refined_zones(existing, focused):
    # Replace a global label only after a local read has a usable physical target.
    def identity(z):
        return z.get("source"), str(z.get("mark","")).lstrip("0")
    best = {identity(z) for z in focused if physical_target(z) and z.get("role") in {"depiction","reference"}}
    confirmed = {identity(z) for z in existing if physical_target(z)}
    return ([z for z in existing if identity(z) not in best]
            + [z for z in focused if physical_target(z) or identity(z) not in best | confirmed])


def _array(properties):
    return {"type":"array", "items":{"type":"object","additionalProperties":False,
            "properties":properties, "required":list(properties)}}

LINK_INSTRUCTION = """Compare every listed X pair and return its verdict with evidence.
Use source_links for a whole plan that locates one or more manufactured items, or a shared
drawing that depicts multiple distinct products. Give one link per supported owner. Use
the island ID of the drawing in source and a Product View island ID in anchor. Cite a product mark,
section arrow, matching geometry or other visible physical correspondence. Keep owners
independent. A reference does not create a merge or change quantity. When distinct items
are visible only in a shared drawing use distinct printed product marks and empty anchors.
Omit ungrounded links and ordinary single-product views. A dimensioned top view can locate
an item even if Discovery called the sheet room context. Read in any orientation.
For each supported link return source, anchor, mark and witness only."""


def add_link_schema(schema, sources, anchors, cross):
    text = {"type": "string"}
    if cross:
        schema["properties"]["cross_sheet_results"] = _array({
            "pair":{"type":"string","enum":list(cross)},
            "verdict":{"type":"string","enum":["same","different","reference","unresolved"]},
            "witness":text})
        schema["required"].append("cross_sheet_results")
    if sources:
        schema["properties"]["source_links"] = _array({
            "source": {"type": "string"}, "anchor": {"type": "string"},
            "mark": {"type": "string"}, "witness": {"type": "string"},
        })
        schema["required"].append("source_links")


def freeze_source_links(catalog, proposals, aliases, group_ids, printed_marks=None):
    """Check the supplied source and owner against the issued inventory."""
    inverse = {alias: raw for raw, alias in aliases.items()}
    marks = {page: {str(m["mark"]).lstrip("0") for m in entries}
             for page, entries in (printed_marks or {}).items()}
    sources, grouped, issues = {}, defaultdict(list), []
    for row in proposals if isinstance(proposals, list) else ():
        if not isinstance(row, dict):
            continue
        token = row.get("source")
        source = catalog.get(token) if isinstance(token, str) else None
        owner, mark, witness = (str(row.get(key) or "").strip() for key in ("anchor", "mark", "witness"))
        owner = inverse.get(owner, owner)
        anchor = group_ids.get(owner)
        if (not source or not witness or (owner and not anchor)
                or catalog.get(owner, {}).get("role") not in (None, "Product View")):
            issues.append({"source": token, "reason": "invalid_source_link"})
            continue
        sid = group_ids.get(source["group_id"], source["group_id"])
        if anchor == sid:
            continue
        if not anchor and (not mark or mark.lstrip("0") not in marks.get(source["page_number"], set())):
            issues.append({"source_id": sid, "reason": "unconfirmed_product_mark"})
            continue
        sources[sid] = dict(source, group_id=sid)
        grouped[sid].append(dict(source_id=sid, anchor=anchor, mark=mark, witness=witness,
                                 bbox=dict(source["bbox"]), role="reference", scope="whole_source"))
    accepted = []
    for sid, rows in grouped.items():
        # An independently marked product may have only one drawing, shared with another
        # product. Its whole image is available, but its unassigned dimensions are not facts.
        independent = {row["mark"] for row in rows if not row["anchor"]}
        for row in rows:
            if not row["anchor"] and len(independent) >= 2:
                row["role"] = "depiction"
            accepted.append(row)
    return dict(contract_version=VERSION, sources=sources, proposals=accepted,
                anchor_marks=[], unresolved=issues)


def retain_reviewed_plan_links(audit, decisions, issued_ids):
    """Preserve an answered reference pair even when the document-wide answer omitted it."""
    pages = {v["visual_group_id"]: v for v in audit.get("view_evidence_packages", ())}
    groups = {issued_ids.get(g["group_id"]): g for g in
              audit.get("registry_decision_audit", {}).get("visual_groups", ())}
    contract = audit.get("source_zones") or dict(contract_version=VERSION, sources={},
                                                proposals=[], anchor_marks=[], unresolved=[])
    claimed = {(r["source_id"], r["anchor"]) for r in contract.get("proposals", ())}
    for d in decisions:
        if d.get("status") != "answered" or d.get("verdict") != "reference" or not d.get("witness"):
            continue
        ids = [issued_ids.get(view) for view in d["views"]]
        if len(set(ids)) != 2 or not all(gid in groups and gid in pages for gid in ids):
            continue
        plans = [gid for gid in ids if groups[gid].get("representation_kind") in PLAN_KINDS]
        if len(plans) != 1:
            continue
        source_id = plans[0]
        anchor = next(gid for gid in ids if gid != source_id)
        if (source_id, anchor) in claimed:
            continue
        source, other = pages[source_id], pages[anchor]
        if source["page_number"] != other["page_number"]:
            continue
        contract["sources"][source_id] = dict(group_id=source_id, page_number=source["page_number"],
            bbox=dict(source["bbox"]), representation_kind=groups[source_id]["representation_kind"],
            **{"class": "object_evidence"})
        contract["proposals"].append(dict(source_id=source_id, anchor=anchor, mark="", role="reference",
            witness=d["witness"], bbox=dict(source["bbox"]), scope="whole_source"))
        claimed.add((source_id, anchor))
    if claimed:
        audit["source_zones"] = contract


def rectangle(box):
    if not isinstance(box, dict):
        return None
    values = [box.get(key) for key in KEYS]
    if not all(type(v) in (int,float) and isfinite(v) for v in values):
        return None
    x,y,r,b = values
    return values if 0 <= x < r and 0 <= y < b else None

def inside(box, frame):
    a, b = rectangle(box), rectangle(frame)
    return bool(a and b and b[0] <= a[0] < a[2] <= b[2] and b[1] <= a[1] < a[3] <= b[3])

def source_catalog(groups):
    catalog = {}
    for group in groups:
        key = group["group_id"]
        if key in catalog or not rectangle(group.get("bbox")):
            raise ValueError("Invalid or repeated Membership source")
        row = {k: group[k] for k in ("group_id", "page_number", "representation_kind",
                                     "role", "mods", "heading_scope", "detail_parent") if k in group}
        row["bbox"] = dict(group["bbox"])
        if group.get("core_bbox"):
            row["core_bbox"] = dict(group["core_bbox"])
        if "role" not in row:
            row["class"] = group["evidence_class"]
        catalog[key] = row
    return catalog

def is_context_plan(row):
    return ((row.get("role") == "Document Context" or row.get("class", row.get("evidence_class")) == "document_context")
            and row.get("representation_kind") in PLAN_KINDS)


def freeze_zones(catalog, proposals, aliases, group_ids, printed_marks=None):
    """Bind model-local labels to frozen coordinates before the object IDs are issued."""
    inverse = {label:raw for raw,label in aliases.items()}
    sources, zones, issues = {}, [], []
    for token, source in catalog.items():
        if is_context_plan(source):
            sid = group_ids.get(source["group_id"], source["group_id"])
            sources[sid] = {**source, "group_id": sid}
    reviewed_plans = set()
    verified = {page:{str(m["mark"]).lstrip("0") for m in marks} for page,marks in (printed_marks or {}).items()}
    for proposal in proposals:
        if not isinstance(proposal, dict):
            continue
        token = proposal.get("source")
        source = catalog.get(token)
        if not source:
            issues.append({"reason":"unknown_source","source":token})
            continue
        source_id = group_ids.get(source["group_id"], source["group_id"])
        sources[source_id] = {**source, "group_id":source_id}
        anchor = proposal.get("anchor","")
        anchor_id = group_ids.get(inverse.get(anchor, anchor))
        coords = proposal.get("bounds")
        mark = str(proposal.get("mark") or "").strip()
        witness = str(proposal.get("witness") or "").strip()
        role = proposal.get("role")
        label = proposal.get("label_bounds")
        basis = proposal.get("target_basis")
        mark_key = mark.lstrip("0") if mark.isdigit() else mark
        whole_plan_reference = (is_context_plan(source) and role == "reference" and basis == "label_only"
                                and coords == [] and label == [] and witness and mark_key
                                and mark_key in verified.get(source["page_number"], set()))
        if is_context_plan(source):
            reviewed_plans.add(source_id)
            if role == "unresolved":
                issues.append(dict(source_id=source_id, mark=mark, reason="plan_without_confirmed_link", witness=witness))
                continue
            if role == "depiction" and (not anchor_id or anchor_id == source_id or not physical_target(proposal)):
                issues.append(dict(source_id=source_id, mark=mark, reason="plan_depiction_without_physical_owner", witness=witness))
                continue
        if basis is not None and not physical_target(proposal):
            if whole_plan_reference:
                coords = [0, 0, 1000, 1000]
            elif role == "reference" and valid_bounds(label):
                coords, basis = label, "label_only"
            else:
                issues.append({"source_id":source_id,"mark":mark,"role":role,"reason":"unresolved_physical_target"})
                continue
        self_anchor = anchor_id == source_id and mark_key in verified.get(source["page_number"],set())
        # A confirmed callout on a context plan may reach the later unique-owner
        # resolver. It can never introduce a physical product by itself.
        deferred_reference = (role == "reference" and is_context_plan(source)
                              and mark_key in verified.get(source["page_number"], set()))
        zone = dict(source_id=source_id, mark=mark, role=role, witness=witness)
        if whole_plan_reference:
            zone["scope"] = "whole_plan_reference"
        if (role not in {"depiction","reference"} or not witness or
                (anchor and (not anchor_id or (anchor_id == source_id and not self_anchor))) or
                (not anchor and (not mark or (role != "depiction" and not deferred_reference))) or
                not isinstance(coords,list) or len(coords)!=4 or
                not all(type(v) is int and 0<=v<=1000 for v in coords) or
                not (coords[0]<coords[2] and coords[1]<coords[3]) or (role == "depiction" and coords==[0,0,1000,1000])):
            issues.append({**zone, "reason":"unresolved_local_scope", "submitted_anchor":anchor,
                           "resolved_anchor":anchor_id, "target_basis":basis,
                           "valid_bounds":valid_bounds(coords), "verified_mark":mark_key in verified.get(source["page_number"],set())})
            continue
        x,y,r,b = rectangle(source["bbox"])
        def scale(values):
            return dict(zip(KEYS,[round(base+v*size/1000) for base,size,v in
                            zip((x,y,x,y),(r-x,b-y,r-x,b-y),values,strict=True)],strict=True))
        bbox = scale(coords)
        if basis is not None:
            zone["target_basis"] = basis
        if valid_bounds(label):
            zone["label_bbox"] = scale(label)
        width = bbox["bottom_right_x"] - bbox["top_left_x"]
        height = bbox["bottom_right_y"] - bbox["top_left_y"]
        if inside(bbox,source["bbox"]) and min(width,height) >= 2:
            zones.append({**zone,"anchor":anchor_id,"bbox":bbox,"self_anchor":self_anchor})
        else:
            issues.append({**zone,"reason":"empty_zone"})
    issues.extend({"source_id": sid, "reason": "plan_not_answered"} for sid, source in sources.items()
                  if is_context_plan(source) and sid not in reviewed_plans)
    # On a mixed source its own ID identifies the depicted pixels, never an owner.
    # On an independently identified view the same ID can corroborate a printed item mark.
    marks_at_source = defaultdict(set)
    for z in zones:
        marks_at_source[z["source_id"]].add(z["mark"].lstrip("0"))
    anchor_marks, scoped = [], []
    for z in zones:
        if z.pop("self_anchor"):
            if z["role"] == "depiction" and len(marks_at_source[z["source_id"]]) == 1:
                anchor_marks.append(z)
                continue
            z["anchor"] = None
        scoped.append(z)
    return dict(contract_version=VERSION, sources=sources, proposals=scoped,
                anchor_marks=anchor_marks, unresolved=issues)

def publish_zones(contract, registry, visual_map):
    """Replace a shared whole source with explicit uses after ordinary Membership is frozen."""
    if not contract or not contract.get("proposals"):
        return
    references_only = contract.get("references_only", False)
    if references_only and any(row["role"] != "reference" or not row["anchor"] for row in contract["proposals"]):
        raise ValueError("Membership references may only enrich existing owners")
    groups = {gid:obj for obj in registry["objects"] for gid in obj["visual_group_ids"]}
    sources = contract["sources"]
    rows = sorted(contract.pop("proposals"), key=lambda row: (
        row["source_id"], row["mark"], row["role"], tuple(row["bbox"][key] for key in KEYS),
        row.get("anchor") or "", row["witness"],
    ))
    marks = defaultdict(set)
    def mark_key(row):
        return (sources[row["source_id"]]["page_number"], row["mark"].lstrip("0"))
    independent_marks = defaultdict(set)
    for row in contract.get("anchor_marks", ()):
        if row["anchor"] in groups:
            independent_marks[mark_key(row)].add(groups[row["anchor"]]["object_id"])
    for row in [*rows,*contract.get("anchor_marks",())]:
        if row["anchor"] in groups and row["mark"]:
            marks[mark_key(row)].add(groups[row["anchor"]]["object_id"])
    # Resolve reference-only uses after a distinct physical depiction has survived
    # the same split, footprint and owner checks as a publishable product.
    outline_sources = defaultdict(list)
    pending_references = []
    by_source = defaultdict(list)
    for row in rows:
        parent = groups.get(row["anchor"])
        if row["anchor"] and not parent:
            contract["unresolved"].append({**row,"reason":"missing_anchor"})
            continue
        matches = marks[mark_key(row)]
        if row.get("scope") == "whole_plan_reference":
            confirmed = independent_marks.get(mark_key(row), set())
            if len(confirmed) != 1 or matches - confirmed or (parent and parent["object_id"] not in confirmed):
                contract["unresolved"].append({**row, "reason": "whole_plan_without_unique_corresponding_view"})
                continue
            matches = confirmed
        if not parent and not matches and row["role"] == "reference":
            pending_references.append(row)
            continue
        if not parent and len(matches)>1:
            contract["unresolved"].append({**row,"reason":"ambiguous_mark"})
            continue
        owner = parent["object_id"] if parent else next(iter(matches), ("mark",mark_key(row)))
        by_source[row["source_id"]].append((owner,row))
    accepted = []
    for sid, uses in by_source.items():
        owners = {owner for owner,_ in uses}
        parent = groups.get(sid)
        # A lone new product mark cannot turn a conventional single view into a split.
        if len(owners)<2 and all(isinstance(o,tuple) for o in owners):
            contract["unresolved"].extend({**row,"reason":"unconfirmed_split"} for _,row in uses)
            continue
        if not references_only and parent and set(parent["visual_group_ids"])-{sid} and parent["object_id"] not in owners:
            contract["unresolved"].extend({**row,"reason":"whole_owner_conflict"} for _,row in uses)
            continue
        accepted.extend((owner,row) for owner,row in uses)
    # A reference can target an existing product only while it has a separate depiction.
    replacing = set() if references_only else {row["source_id"] for _,row in accepted}
    physical_owners = {owner for owner,row in accepted if row["role"] == "depiction"}
    invalid_sources = {row["source_id"] for owner,row in accepted if row["role"] == "reference"
                       and owner not in physical_owners and owner in {p["object_id"] for p in groups.values()}
                       and not any(gid not in replacing and obj["object_id"] == owner for gid,obj in groups.items())}
    contract["unresolved"].extend({**row,"reason":"reference_without_physical_owner"}
                                  for _,row in accepted if row["source_id"] in invalid_sources)
    accepted = [(o,row) for o,row in accepted if row["source_id"] not in invalid_sources]
    # Never silently assign the same footprint to competing products.
    footprints = defaultdict(set)
    for owner,row in accepted:
        if row["role"] == "depiction" and row.get("scope") != "whole_source":
            footprints[(row["source_id"],tuple(row["bbox"].values()))].add(owner)
    unusable = {sid for (sid,_), owners in footprints.items() if len(owners)>1}
    if unusable:
        contract["unresolved"].extend({**row,"reason":"ambiguous_footprint"} for _,row in accepted if row["source_id"] in unusable)
        accepted = [(o,row) for o,row in accepted if row["source_id"] not in unusable]
    for owner, row in accepted:
        if row["role"] == "depiction" and row.get("target_basis") == "outline":
            outline_sources[mark_key(row)].append((owner, row["source_id"]))
    for row in pending_references:
        sid = row["source_id"]
        matches = outline_sources[mark_key(row)]
        parent = groups.get(sid)
        has_other_views = parent and set(parent["visual_group_ids"]) - {sid}
        if (row.get("target_basis") == "matching_projection" and len(matches) == 1
                and matches[0][1] != sid and sid not in unusable and sid not in invalid_sources
                and (not has_other_views or parent["object_id"] == matches[0][0])):
            accepted.append((matches[0][0], row))
        else:
            reason = "ambiguous_mark" if len(matches) > 1 else "reference_without_owner"
            contract["unresolved"].append({**row, "reason": reason})
    objects = {obj["object_id"]:obj for obj in registry["objects"]}
    replaced = set() if references_only else {row["source_id"] for _,row in accepted}
    for obj in objects.values():
        obj["visual_group_ids"] = [gid for gid in obj["visual_group_ids"] if gid not in replaced]
    next_id = 1
    new_ids = {}
    uses, seen = [], set()
    for owner,row in accepted:
        sid = row["source_id"]
        source = sources[sid]
        if isinstance(owner,tuple):
            if owner not in new_ids:
                while f"object-{next_id:03d}" in objects:
                    next_id += 1
                oid = new_ids[owner] = f"object-{next_id:03d}"
                objects[oid] = dict(object_id=oid, transport_label=row["mark"],quantity=1,quantity_explicit=False,
                                    identity_pages=[],estimation_evidence_pages=[],visual_group_ids=[],
                                    visual_identity=row["witness"],boundary_basis="localized fabricated product")
            owner = new_ids[owner]
        signature = (owner,sid,tuple(row["bbox"].values()),row["role"])
        if references_only and "fact_ids" in row.get("location", {}):
            signature += (row["location"]["region"],)
        if signature in seen:
            continue
        seen.add(signature)
        zone_id = f"zone-{len(uses)+1:04d}"
        obj = objects[owner]
        # References enrich a known owner without becoming an extra production view.
        page = source["page_number"]
        if page not in obj["estimation_evidence_pages"]:
            obj["estimation_evidence_pages"].append(page)
        if row["role"] == "depiction":
            if page not in obj["identity_pages"]:
                obj["identity_pages"].append(page)
            obj["visual_group_ids"].append(zone_id)
            visual_map.setdefault("_registry_owned_evidence",[]).append(
                dict(group_id=zone_id,page_number=page,bbox=row["bbox"],representation_kind=source["representation_kind"],
                     visual_description=row["witness"]))
        uses.append({**row,"zone_id":zone_id,"object_id":owner})
    registry["objects"] = [obj for obj in objects.values() if obj["visual_group_ids"]]
    contract["zones"] = uses
    contract["replaced_sources"] = sorted(replaced)


def zone_packages(contract, original_packages, frames, coordinate=None, page_readings=()):
    """Validate the saved interface; expose only explicitly scoped physical regions."""
    if contract.get("contract_version") != VERSION:
        raise ValueError("Unsupported Detection source zone contract")
    sources = contract["sources"]
    by_id = {p["visual_group_id"]:p for p in original_packages}
    zones = {}
    for row in contract.get("zones", []):
        sid, zid, owner = row["source_id"], row["zone_id"], row["object_id"]
        source = sources[sid]
        frame = frames.get(source["page_number"], {}).get("fusion_dimensions", {})
        page_box = dict(zip(KEYS, [0,0,frame.get("width"),frame.get("height")],strict=True))
        if (not re.fullmatch(r"zone-[0-9]{4,}",zid) or not inside(source["bbox"],page_box) or not inside(row["bbox"],source["bbox"])
                or zid in zones or zid in by_id or not owner or not row.get("witness")
                or row["role"] not in {"reference","depiction"}):
            raise ValueError("Invalid Detection source zone")
        if sid in by_id and by_id[sid]["page_number"] != source["page_number"]:
            raise ValueError("Foreign source page for zone")
        zones[zid] = dict(visual_group_id=zid, page_number=source["page_number"],bbox=row["bbox"],
                          source_id=sid, source_bbox=source["bbox"], object_id=owner,
                          representation_kind=source["representation_kind"], role=row["role"],
                          mark=row["mark"], witness=row["witness"], source_facts=[])
        if row.get("scope") == "whole_source":
            zones[zid]["scope"] = "whole_source"
        if row.get("target_basis"):
            zones[zid]["target_basis"] = row["target_basis"]
        if row.get("label_bbox"):
            zones[zid]["label_bbox"] = row["label_bbox"]
    for zone in zones.values():
        if zone["role"] != "depiction" or zone.get("scope") == "whole_source":
            continue
        source = zone["source_id"]
        facts = [*by_id.get(source,{}).get("source_facts",()), *(coordinate or {}).get("view_readings",{}).get(source,()),
                 *(row for row in page_readings if row.get("page_number")==zone["page_number"])]
        seen_facts = set()
        for fact in facts:
            fid = fact.get("fact_id")
            if not fid or fid in seen_facts or fact.get("coordinate_basis") == "unlocalized":
                continue
            if not inside(fact.get("bbox"), zone["bbox"]):
                continue
            if any(other["role"] == "depiction" and other["source_id"] == zone["source_id"] and other["object_id"] != zone["object_id"]
                   and inside(fact.get("bbox"), other["bbox"]) for other in zones.values()):
                continue
            zone["source_facts"].append(fact)
            seen_facts.add(fid)
    return zones


def reconcile_anchor_ownership(contract, candidate_edges, printed_marks):
    """Resolve whole-view edges against localized, uniquely marked owner depictions."""
    from agents.schemas.detection_registry_schema import derive_detection_proof_components

    if not contract or not contract.get("anchor_marks"):
        return set(), []
    marked = defaultdict(dict)
    for row in contract["anchor_marks"]:
        source = row["source_id"]
        if row["role"] == "depiction" and row["anchor"] == source and row["witness"]:
            page = contract["sources"][source]["page_number"]
            proof = next((m for m in printed_marks.get(page, ())
                          if m["mark"].lstrip("0") == row["mark"].lstrip("0")), None)
            if proof:
                marked[page][source] = {**row,"refs":[proof["label_ref"],proof["value_ref"]]}
    blocked, additions = set(), []
    def pair(edge):
        return tuple(sorted((edge["group_id_a"], edge["group_id_b"])))
    for page, rows in marked.items():
        marks = {v: row["mark"].lstrip("0") for v,row in rows.items()}
        if len(set(marks.values())) < 2:
            continue
        for edge in candidate_edges:
            a,b = pair(edge)
            if a in marks and b in marks and marks[a] != marks[b]:
                blocked.add((a,b))
        retained = [e for e in candidate_edges if pair(e) not in blocked]
        ids = {v for e in retained for v in pair(e)}
        for component in derive_detection_proof_components(retained, visual_group_ids=ids):
            if len({marks[v] for v in component if v in marks}) > 1:
                # An unmarked view provides no way to choose between conflicting owners.
                group = set(component)
                blocked.update(pair(e) for e in retained if set(pair(e)) <= group
                               and len(set(pair(e)) & marks.keys()) == 1)
        present = {pair(e) for e in retained} - blocked
        for mark in sorted(set(marks.values())):
            members = sorted(v for v in marks if marks[v] == mark)
            anchor = members[0]
            for view in members[1:]:
                if (anchor,view) in present:
                    continue
                facts = [{"evidence_type":"explicit_document_relation","evidence_pages":[page],
                          "source_fact_ids":rows[v]["refs"], "observation":rows[v]["witness"],
                          "source_view_id":v, "source_bbox":rows[v]["bbox"]}
                         for v in (anchor,view)]
                additions.append({"group_id_a":anchor,"group_id_b":view,"page_a":page,"page_b":page,
                                  "same_page":True,"relationship":"same_object_view","evidence_facts":facts,
                                  "commercial_inseparability":"Both whole depictions were independently assigned to printed item "+mark})
    return blocked, additions
