"""Page-scoped references and the shared Detection island contract."""

import json
from copy import deepcopy
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from agents.detection_coordinates import near_contains
from agents.detection_observations import combine
from agents.detection_page_fusion import center, inside, rectangle, union, valid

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
    prompt, unit_rule = approved.split("[H] DOCUMENT UNIT")
    approved = prompt.strip()
    if verification:
        schema["$defs"] = contract()[1]["$defs"]
        # Keep geometry, type and exclusion rules. The response is a decision per zone.
        rules = approved[approved.index("[B] FIND ISLANDS"):approved.index("[G] FINAL CHECK")]
        approved = (ROOT / "prompts" / "detection_island_verification.md").read_text().strip()
        approved += "\n\n## Island rules for the supplied zones\n\n" + rules.strip()
    elif units:
        schema["properties"]["dimension_unit"] = {"type": "string", "enum": ["mm", "cm", "m", "unknown"]}
        schema["required"].append("dimension_unit")
        approved += "\n\n[H] DOCUMENT UNIT" + unit_rule
    Draft202012Validator.check_schema(schema)
    return approved, schema, Draft202012Validator(schema)


def dimensions(frame):
    f = frame.get("fusion_dimensions", frame)
    return int(f["width"]), int(f["height"])


def response_schema(batch, *, verify=False, units=False):
    """Bind IDs supplied by Python once per page or zone."""
    schema = deepcopy(contract(verify, units)[1])
    sheet = schema["$defs"]["sheet"]
    sheet["required"].remove("p")
    del sheet["properties"]["p"]
    field = "checks" if verify else "sheets"
    item = schema["properties"][field]["items"]
    if verify:
        for choice in item["anyOf"]:
            choice["required"].remove("z")
            del choice["properties"]["z"]
        schema["$defs"]["decision"] = item
        item = {"$ref": "#/$defs/decision"}
    keys = [r["z"] if verify else f"p{r['p']}" for r in batch]
    if not keys or len(keys) != len(set(keys)):
        raise ValueError("Empty or duplicate request scope")
    schema["properties"][field] = {
        "type": "object", "additionalProperties": False,
        "properties": {key: item for key in keys}, "required": keys,
    }
    return schema


def bind_response(data, batch, *, verify=False):
    """Restore the local page references for validation and storage."""
    field = "checks" if verify else "sheets"
    if not isinstance(data, dict) or not isinstance(data.get(field), dict):
        raise ValueError("Missing keyed reply")
    supplied = data[field]
    scope = {(job["z"] if verify else f"p{job['p']}"): job["p"] for job in batch}
    if supplied.keys() - scope.keys():
        raise ValueError("Unexpected scope")
    rows = []
    for key, p in scope.items():
        if key not in supplied:
            continue
        item = supplied[key]
        if not isinstance(item, dict) or ("z" if verify else "p") in item:
            item = {}
        row = dict(item)
        if verify:
            row["z"] = key
            if isinstance(row.get("patch"), dict):
                patch = row["patch"]
                row["patch"] = {} if "p" in patch else dict(patch, p=p)
        else:
            row["p"] = p
        rows.append(row)
    return {**data, field: rows}


def merge_graphics(page, image=None):
    """Pair independent graphic observations only at one unambiguous print location."""
    regions = page["cr"]
    left, right = [], []
    for ref, row in regions.items():
        kinds = {kind for kind, _ in row["sources"]}
        if kinds == {"mistral_graphic_region"}:
            left.append(ref)
        elif kinds == {"pdf"}:
            right.append(ref)
    neighbors = defaultdict(list)
    ink = transform = None
    for m in left:
        a = regions[m]["box"]
        for f in right:
            b = regions[f]["box"]
            common = intersection(a, b)
            if not common:
                continue
            if common < .95 * max(area(a), area(b)):
                # A PDF image may have a thin white border in the other observation.
                # Require containment, close edges AND the same printed content.
                if image is None or common != min(area(a), area(b)):
                    continue
                outer, inner = (a, b) if area(a) > area(b) else (b, a)
                if any(abs(outer[i] - inner[i]) > .05 * (outer[i%2+2] - outer[i%2])
                       for i in range(4)):
                    continue
                if ink is None:
                    from io import BytesIO
                    import numpy as np
                    from PIL import Image, ImageOps
                    from agents.detection_coordinates import PixelMap
                    with Image.open(BytesIO(image)) as src:
                        gray = ImageOps.exif_transpose(src).convert("L")
                        transform = PixelMap(page["size"], gray.size)
                        ink = np.asarray(gray) < 240

                def printed(box):
                    x, y, u, v = transform.box(box, enclosing=True)
                    return int(ink[y:v, x:u].sum())

                total = printed(outer)
                if not total or printed(inner) < .95 * total:
                    continue
            neighbors[m].append(f)
            neighbors[f].append(m)
    for m in left:
        if len(neighbors[m]) != 1 or len(neighbors[neighbors[m][0]]) != 1:
            continue
        first, second = regions[m], regions.pop(neighbors[m][0])
        a, b = first["box"], second["box"]
        first["source_boxes"] = [a] * len(first["sources"]) + [b] * len(second["sources"])
        first["sources"].extend(second["sources"])
        first["box"] = union((a, b))


def mark_context_graphics(pages):
    """Retain embedded assets. A PDF object can be reused by many title panels."""
    import re

    assets = defaultdict(set)
    placements = []
    for p, page in pages.items():
        w, h = page["size"]
        for ref, region in page["cr"].items():
            if {kind for kind, _ in region["sources"]} != {"pdf"}:
                continue
            b = region["box"]
            # A small raster embedded inside one drawing is checked with that
            # drawing. A separate small image must still get its own decision.
            parents = [
                key for key, r in page["cr"].items()
                if any(k == "mistral_graphic_region" for k, _ in r["sources"])
                and near_contains(r["box"], b)
                and area(b) < .002 * area(r["box"])
            ]
            if len(parents) == 1:
                region["embedded_in"] = parents[0]
                continue
            x, y = center(b)
            if area(b) > .01*w*h or min(x/w, y/h, 1-x/w, 1-y/h) > .1:
                continue
            # The PDF xref identifies the actual resource, not its coordinates.
            match = re.search(r"-X([1-9]\d*)-I", str(region["sources"][0][1]))
            if match:
                assets[match[1]].add(p)
                placements.append((match[1], region))
    for asset, row in placements:
        if len(assets[asset]) >= 3:
            row["margin_asset"] = True


def build_pages(package, facts, regions, frames, *, images=None):
    """Evidence is merged only at the same printed position. Alias tables never leave the run."""
    ev = package.get("evidence", {})
    readings = combine(package, facts)
    pages = {
        n: dict(p=n, size=dimensions(f), ev=readings.get(n, []), cr={}, vectors=[])
        for n, f in frames.items()
    }
    titles = defaultdict(set)
    for row in ev.get("text_blocks", ()):
        if row.get("block_type") == "title":
            titles[row["page_number"]].add(valid(row.get("bbox")))
    for n, page in pages.items():
        page["titles"] = {
            r["id"] for r in page["ev"] if r["box"] and r["box"] in titles[n]
        }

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
    for n, page in pages.items():
        merge_graphics(page, images[n - 1] if images is not None else None)
    mark_context_graphics(pages)
    for i, r in enumerate(ev.get("vector_line_segments", ())):
        n = r.get("page_number")
        if n in pages and r.get("start") and r.get("end"):
            pages[n].setdefault("vector_ids", []).append(i)
            pages[n]["vectors"].append([round(r[k][axis]) for k in ("start", "end") for axis in ("x", "y")])
    return pages


def wire(page):
    return dict(
        p=page["p"],
        size=page["size"],
        ev=[[r["id"], r["box"], r["text"]] + (["suspect"] if r.get("suspect") else []) for r in page["ev"]],
        cr=[
            [key, r["box"]] + (["text"] if {k for k, _ in r.get("sources", ())} == {"fusion_text_cluster"} else [])
            for key, r in page["cr"].items()
        ],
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


def graphic_refs(island, page):
    """A region may enclose multiple views, or be a fragment of one."""
    b = island["bbox"]
    c = island["core_bbox"]
    for key, candidate in page["cr"].items():
        q = candidate["box"]
        if intersection(q, b) and (inside(center(q), b) or inside(center(c), q)):
            yield key


def locate(cards, page, *, final=False):
    """Internal references in source pixels. Never sent as model assignments."""
    for v in cards:
        b = v["bbox"]
        for key in ("edge_readings", "edge_regions", "vector_indices"):
            v.pop(key, None)
        v["ev"] = []
        v["cr"] = list(graphic_refs(v, page))
        edges = []
        for r in page["ev"]:
            q = r["box"]
            if not q or not (overlap := intersection(b, q)):
                continue
            if inside(center(q), b):
                v["ev"].append(r["id"])
            if overlap < area(q):
                edges.append(r["id"])
        if final:
            # Preserve the full records across boundaries, including shared sources.
            if edges:
                v["edge_readings"] = edges
            boundary = [k for k, r in page["cr"].items()
                        if 0 < intersection(b, r["box"]) < area(r["box"])]
            if boundary:
                v["edge_regions"] = boundary
            if page.get("vectors"):
                import cv2

                x, y, u, d = b
                window = (x, y, u - x + 1, d - y + 1)
                v["vector_indices"] = [
                    page["vector_ids"][j] for j, s in enumerate(page["vectors"])
                    if cv2.clipLine(window, tuple(s[:2]), tuple(s[2:]))[0]
                ]


def reply_sheet(sheet):
    """Project the Python inventory back onto the closed correction schema."""
    return dict(p=sheet["p"], excluded=sheet["excluded"], islands=[
        {k: v[k] for k in ("t", "core_bbox", "bbox", "mods") if k in v}
        for v in sheet["islands"]
    ])


def reconcile_candidates(sheet, page):
    """Isolate bad exclusions. Determine geometric coverage after projection."""
    issued = page["cr"]
    issues = []

    def record(reason, ref=None):
        issues.append(dict(p=page["p"], reason=reason, **({"cr": ref} if ref in issued else {})))

    if not isinstance(sheet.get("excluded"), list):
        return issues
    if any(isinstance(row, dict) and set(row) - {"region_id", "why"} for row in sheet["excluded"]):
        return issues  # Unknown output fields must fail the closed schema.
    reasons = defaultdict(set)
    for row in sheet["excluded"]:
        ref = row.get("region_id") if isinstance(row, dict) else None
        if not isinstance(ref, str) or ref not in issued:
            record("unknown_exclusion")
            continue
        why = row.get("why")
        if not isinstance(why, str) or not why.strip() or set(row) != {"region_id", "why"}:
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
            sheet["excluded"].append(dict(region_id=ref, why=next(iter(options))))
    return issues


def validate(sheet, page, *, correction=False):
    """Check after transport, including constraints omitted from the provider grammar."""
    if sheet["p"] != page["p"]:
        raise ValueError("foreign page")
    claimed = set()
    w, h = page["size"]
    for island in sheet["islands"]:
        for k in ("core_bbox", "bbox"):
            contain(island[k], w, h)
        if correction and intersection(island["bbox"], island["core_bbox"]) != area(island["core_bbox"]):
            raise ValueError("correction clips the core")
        claimed.update(graphic_refs(island, page))
    excluded = [x["region_id"] for x in sheet["excluded"]]
    excluded_ids = set(excluded)
    if len(excluded_ids) != len(excluded):
        raise ValueError("duplicate candidate exclusion")
    if correction and claimed & excluded_ids:
        raise ValueError("candidate both covered and excluded")
    if not (claimed | excluded_ids) <= page["cr"].keys():
        raise ValueError("unknown candidate ID")
    if any(not x["why"].strip() for x in sheet["excluded"]):
        raise ValueError("blank candidate exclusion reason")
    missing = page["cr"].keys() - claimed - excluded_ids
    if correction and missing:
        raise ValueError("correction loses a candidate")
    return sorted(missing)


def issue_ids(sheets, pages=None, *, classify=None):
    """Assign IDs after reconciliation. No model ID is ever an island identity."""
    indexed = {}
    originals = {}
    for sheet in sorted(sheets, key=lambda s: s["p"]):

        def order(v):
            x, y, u, b = v["core_bbox"]
            return y, x, b, u, v["t"], v["bbox"], sorted(v.get("mods", []))

        for i, v in enumerate(sorted(sheet["islands"], key=order), 1):
            key = f"sheet-{sheet['p']}-view-{i}"
            originals[key] = v
            indexed[key] = dict(v, p=sheet["p"], role=role(v))
    if classify and indexed:
        labels = classify(indexed)
        if labels.keys() == indexed.keys():
            for key, view in indexed.items():
                originals[key]["t"] = view["t"] = labels[key]
                view["role"] = role(view)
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
            for kind, ref in pages[s["p"]]["cr"][row["region_id"]]["sources"]:
                if kind != "pdf":
                    excluded.append(dict(candidate_region_id=ref, reason=row["why"]))
    return dict(
        visual_groups=groups, classifications=classes, candidate_region_exceptions=excluded
    ), coverage
