"""Detection 13.3. Page-scoped references and the shared island contract."""

import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from agents.detection_observations import combine
from agents.detection_page_fusion import rectangle, valid

ROOT = Path(__file__).parent
PRODUCT = frozenset(
    "front_elevation rear_elevation side_elevation top_view bottom_view technical_3d assembly_view exploded_view".split()
)
CONTEXT = frozenset("architectural_plan floor_plan heading legend title_block cover sheet_index".split())


def role(view):
    if view["t"] in CONTEXT:
        return "Document Context"
    if view["t"] in PRODUCT and not view.get("mods"):
        return "Product View"
    return "Supporting Evidence"


def pack(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


@lru_cache
def contract(verification=False, units=False):
    name = "island_verification" if verification else "island_discovery"
    schema = json.loads((ROOT / "schemas" / (name + ".json")).read_text())
    approved = (ROOT / "prompts" / "detection_discovery.md").read_text().strip()
    if verification:
        schema["$defs"] = contract()[1]["$defs"]
        # Share the exact definitions, not the initial task or its response instructions.
        rules = approved.removeprefix("# DISCOVERY").split("## Final check")[0]
        approved = (
            rules.strip()
            + "\n\n"
            + (ROOT / "prompts" / "detection_island_verification.md").read_text().strip()
        )
    elif units:
        schema["properties"]["drawing_scale"] = {"type": "string", "enum": ["mm", "cm", "m", "unknown"]}
        schema["required"].append("drawing_scale")
        approved += (
            "\nFor drawing_scale, give the printed dimension unit only if supported. Otherwise use unknown."
        )
    Draft202012Validator.check_schema(schema)
    return approved, schema, Draft202012Validator(schema)


def dimensions(frame):
    f = frame.get("fusion_dimensions", frame)
    return int(f["width"]), int(f["height"])


def build_pages(package, facts, regions, frames):
    """Evidence is merged only at the same printed position. Alias tables never leave the run."""
    ev = package.get("evidence", {})
    readings = combine(package, facts)
    pages = {
        n: dict(p=n, size=dimensions(f), ev=readings.get(n, []), cr={}, vectors=[])
        for n, f in frames.items()
    }
    # Local metadata is never part of the model schema or the geometry contract.
    origins = defaultdict(dict)
    for row in ev.get("text_blocks", ()):
        if row.get("source") == "native_pdf_text" or row.get("block_type") == "title":
            kind = "titles" if row.get("block_type") == "title" else "native"
            origins[row["page_number"]][valid(row.get("bbox"))] = kind
    corrected = {
        pc["page_number"]: {k for r in pc.get("selection", {}).get("substitutions", ())
                            if "observation" in r for k in r["winners"]}
        for pc in ev.get("page_comparison", ())
    }
    for n, page in pages.items():
        for r in page["ev"]:
            if r["box"] and (kind := origins[n].get(r["box"])):
                page.setdefault(kind, set()).add(r["id"])
            if corrected.get(n, set()).intersection(r["refs"]):
                page.setdefault("replacements", set()).add(r["id"])

    def add(n, b, kind, source):
        if n not in pages or not b:
            return
        candidates = pages[n]["cr"]
        match = next((c for c in candidates.values() if c["box"] == b), None)
        if match is None:
            match = candidates[f"c{len(candidates) + 1}"] = {"box": b, "sources": []}
        match["sources"].append([kind, source])

    for r in regions:
        add(r["page_number"], valid(r.get("bbox")), r.get("basis", "graphic"), r["candidate_region_id"])
    for i, r in enumerate(ev.get("graphic_regions", ())):
        add(r["page_number"], valid(r.get("bbox")), "pdf", r.get("graphic_id", str(i)))
    for i, r in enumerate(ev.get("vector_line_segments", ())):
        n = r.get("page_number")
        if n in pages and r.get("start") and r.get("end"):
            pages[n]["vectors"].append([round(r[k][axis]) for k in ("start", "end") for axis in ("x", "y")])
    return pages


def wire(page):
    return dict(
        p=page["p"],
        size=page["size"],
        ev=[[r["id"], r["box"], r["text"]] + (["suspect"] if r.get("suspect") else []) for r in page["ev"]],
        cr=[[key, r["box"]] for key, r in page["cr"].items()],
        vectors=page["vectors"],
    )


def area(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def intersection(a, b):
    return area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def iou(a, b):
    overlap = intersection(a, b)
    return overlap / max(1, area(a) + area(b) - overlap)


def contain(box, w, h):
    x, y, r, b = box
    if not (0 <= x < r <= w and 0 <= y < b <= h):
        raise ValueError("island rectangle outside the source frame")


def reconcile_candidates(sheet, page):
    """Isolate faulty graphic references before validating the rest of the sheet."""
    issued = page["cr"]
    issues = []
    claimed = set()

    def record(reason, ref=None):
        # Never log arbitrary provider strings as IDs.
        issues.append(dict(p=page["p"], reason=reason, **({"cr": ref} if ref in issued else {})))

    if isinstance(sheet.get("islands"), list):
        for island in sheet["islands"]:
            if not isinstance(island, dict) or not isinstance(island.get("cr"), list):
                continue  # The schema reports structural errors.
            refs = {}
            for ref in island["cr"]:
                if not isinstance(ref, str) or ref not in issued:
                    record("unknown_candidate_link")
                elif ref in refs:
                    record("duplicate_candidate_link", ref)
                else:
                    refs[ref] = None
            island["cr"] = list(refs)
            claimed.update(refs)
    if not isinstance(sheet.get("excluded"), list):
        return issues
    reasons = defaultdict(set)
    disputed = set()
    for row in sheet["excluded"]:
        ref = row.get("cr") if isinstance(row, dict) else None
        if not isinstance(ref, str) or ref not in issued:
            record("unknown_exclusion")
            continue
        if ref in claimed:
            if ref not in disputed:
                record("covered_and_excluded", ref)
                disputed.add(ref)
            continue
        why = row.get("why")
        if not isinstance(why, str) or not why.strip() or set(row) != {"cr", "why"}:
            record("invalid_exclusion", ref)
            continue
        reason = why.strip()
        if reason in reasons[ref]:
            record("duplicate_exclusion", ref)
        reasons[ref].add(reason)
    sheet["excluded"] = []
    for ref, options in reasons.items():
        if len(options) > 1:
            record("conflicting_exclusions", ref)
        else:
            sheet["excluded"].append(dict(cr=ref, why=next(iter(options))))
    return issues


def validate(sheet, page, frames, *, correction=False):
    """Check after transport, including constraints omitted from the provider grammar."""
    if sheet["p"] != page["p"]:
        raise ValueError("foreign page")
    ids = {r["id"]: r for r in page["ev"]}
    claimed = set()
    w, h = page["size"]
    for island in sheet["islands"]:
        if not set(island["ev"]) <= ids.keys():
            raise ValueError("unknown evidence ID")
        if "kv" in island and island["t"] != "title_block":
            raise ValueError("fields outside title block")
        for key, val in island.get("kv", ()):
            if key == val or key not in ids or val not in ids:
                raise ValueError("unknown stamp field")
            for ref in (key, val):
                if ref not in island["ev"]:
                    island["ev"].append(ref)
        if proof := island.get("detail_parent"):
            if (
                "detail" not in island.get("mods", [])
                or proof["p"] not in frames
                or not proof["feature"].strip()
                or not proof["adds"].strip()
            ):
                raise ValueError("invalid detail evidence")
            contain(proof["area"], *dimensions(frames[proof["p"]]))
        for k in ("core_bbox", "bbox"):
            contain(island[k], w, h)
        if correction and intersection(island["bbox"], island["core_bbox"]) != area(island["core_bbox"]):
            raise ValueError("correction clips the core")
        claimed.update(island["cr"])
    excluded = [x["cr"] for x in sheet["excluded"]]
    excluded_ids = set(excluded)
    if len(excluded_ids) != len(excluded):
        raise ValueError("duplicate candidate exclusion")
    if claimed & excluded_ids:
        raise ValueError("candidate both covered and excluded")
    if not (claimed | excluded_ids) <= page["cr"].keys():
        raise ValueError("unknown candidate ID")
    if any(not x["why"].strip() for x in sheet["excluded"]):
        raise ValueError("blank candidate exclusion reason")
    missing = page["cr"].keys() - claimed - excluded_ids
    if correction and missing:
        raise ValueError("correction loses a candidate")
    return sorted(missing)


def issue_ids(sheets, pages=None):
    """Assign IDs after reconciliation. No model ID is ever an island identity."""
    indexed = {}
    for sheet in sorted(sheets, key=lambda s: s["p"]):

        def order(v):
            x, y, u, b = v["core_bbox"]
            return y, x, b, u, v["t"], sorted(v["ev"]), sorted(v["cr"]), v["bbox"], sorted(v.get("mods", []))

        for i, v in enumerate(sorted(sheet["islands"], key=order), 1):
            indexed[f"sheet-{sheet['p']}-view-{i}"] = dict(v, p=sheet["p"], role=role(v))
    for gid, view in indexed.items():
        proof = view.pop("detail_parent", None)
        if not proof:
            continue
        parents = [
            key
            for key, other in indexed.items()
            if key != gid
            and other["p"] == proof["p"]
            and intersection(other["core_bbox"], proof["area"]) == area(proof["area"])
        ]
        if len(parents) == 1:
            view["detail_parent"] = parents[0]
    cyclic = set()
    for gid in indexed:
        path = []
        while gid and gid not in path:
            path.append(gid)
            gid = indexed[gid].get("detail_parent")
        if gid:
            cyclic.update(path[path.index(gid) :])
    for gid in cyclic:
        indexed[gid].pop("detail_parent")
    for view in indexed.values():
        if view["t"] != "heading" or not pages:
            continue
        scopes = pages[view["p"]].get("heading_scopes", {})
        for ref in view["ev"]:
            scope = scopes.get(ref)
            if scope == "page":
                view["heading_scope"] = "page"
                break
            if scope:
                targets = [
                    key for key, other in indexed.items()
                    if other["p"] == view["p"] and other["t"] != "heading"
                    and any(other["core_bbox"] == member["core_bbox"] and other["t"] == member["t"]
                            for member in scope)
                ]
                if len(targets) >= 2:
                    view["heading_scope"] = targets
    return indexed


def registry_projection(sheets, pages, indexed):
    """Translate at the existing Membership boundary. The complete three-role inventory is retained."""
    kinds = {
        "technical_3d": "technical_3d_line_drawing",
        "exploded_view": "assembly_view",
        "photograph": "presentation_render",
        "render": "presentation_render",
        "heading": "text_notes",
        "cover": "title_page",
        "specification_table": "schedule",
        "unknown": "text_notes",
    }
    groups, classes, coverage, excluded = [], [], [], []
    for p in sorted(pages):
        ids = []
        for gid, v in indexed.items():
            if v["p"] != p:
                continue
            ids.append(gid)
            kind = kinds.get(v["t"], v["t"])
            primary = v["role"] == "Product View"
            attach = v["t"] in {"render", "photograph"} and "reference" not in v.get("mods", [])
            x, y, r, b = v["core_bbox"]
            w, h = pages[p]["size"]
            hint = (
                ("top", "middle", "bottom")[min(2, 3 * (y + b) // (2 * h))]
                + " "
                + ("left", "centre", "right")[min(2, 3 * (x + r) // (2 * w))]
            )
            groups.append(
                dict(
                    group_id=gid,
                    page_number=p,
                    location_hint=hint,
                    representation_kind=kind,
                    bbox=rectangle(v["bbox"]),
                    core_bbox=rectangle(v["core_bbox"]),
                )
            )
            classes.append(
                dict(
                    group_id=gid,
                    evidence_class="object_evidence" if primary or attach else "document_context",
                    classification_reason=v["role"] + " / " + v["t"],
                )
            )
        coverage.append(dict(page_number=p, visual_group_ids=ids))
    for s in sheets:
        for row in s["excluded"]:
            for kind, ref in pages[s["p"]]["cr"][row["cr"]]["sources"]:
                if kind != "pdf":
                    excluded.append(dict(candidate_region_id=ref, reason=row["why"]))
    return dict(
        visual_groups=groups, classifications=classes, candidate_region_exceptions=excluded
    ), coverage
