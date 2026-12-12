"""Compare authored drawing regions with the technical views retained by Discovery."""
from collections import defaultdict
from itertools import combinations

from agents.detection_shared_sources import rectangle


def overlap(left, right):
    x, y, r, b = left
    u, v, s, t = right
    return max(0, min(r, s) - max(x, u)) * max(0, min(b, t) - max(y, v))


def area(box):
    return (box[2] - box[0]) * (box[3] - box[1])


def view_coverage(payload, candidates):
    classes = {c["group_id"]: c["evidence_class"] for c in payload["classifications"]}
    technical = defaultdict(list)
    for view in payload["visual_groups"]:
        box = rectangle(view.get("bbox"))
        if (box and view.get("evidence_class",classes.get(view["group_id"])) == "object_evidence"
                and view.get("representation_kind") != "presentation_render"):
            technical[view["page_number"]].append(box)
    sources = defaultdict(dict)
    for source in candidates:
        box = rectangle(source.get("bbox"))
        if source.get("basis") == "mistral_graphic_region" and box:
            sources[source["page_number"]][source["candidate_region_id"]] = box
    audit = {}
    for page, views in technical.items():
        regions = sources[page]
        matches, combined, clipped = set(), set(), set()
        for outer in views:
            inner = []
            for key, box in regions.items():
                intersection = overlap(outer, box)
                coverage = intersection / area(box)
                iou = intersection / (area(box) + area(outer) - intersection)
                if coverage >= .65 and iou >= .50:
                    matches.add(key)
                if coverage >= .82 and .18 <= area(box)/area(outer) <= .80:
                    inner.append(key)
                if .03 <= coverage <= .35:
                    clipped.add(key)
            for a,b in combinations(inner,2):
                if overlap(regions[a],regions[b]) <= .10 * min(area(regions[a]),area(regions[b])):
                    combined.update((a,b))
        audit[page] = {"matched":sorted(matches), "combined":sorted(combined),
                       "clipped":sorted(clipped - matches), "technical_boxes":views}
    return audit


def better_coverage(before, after):
    """Preserve previously located sources and views, including views without an OCR proposal."""
    if not after or not set(before["matched"]) < set(after["matched"]):
        return False
    if not (set(before["combined"]) | set(before["clipped"])) & (set(after["matched"]) - set(before["matched"])):
        return False
    for old in before["technical_boxes"]:
        # For a split, integrate the covered area once even when the new views overlap.
        parts = [(max(old[0],v[0]),max(old[1],v[1]),min(old[2],v[2]),min(old[3],v[3]))
                 for v in after["technical_boxes"] if overlap(old,v)]
        xs = sorted({x for p in parts for x in (p[0],p[2])})
        covered = 0
        for left, right in zip(xs,xs[1:]):
            end = old[1]
            for y,b in sorted((p[1],p[3]) for p in parts if p[0] <= left and right <= p[2]):
                covered += (right-left) * max(0,b-max(y,end))
                end = max(end,b)
        if covered < .6 * area(old):
            return False
    return True

def repair_review_scale(payload, candidates, frames):
    """Resolve a page-wide review/fusion frame confusion only with unique independent source matches."""
    by_page = defaultdict(list)
    for row in candidates:
        if row.get("basis") == "mistral_graphic_region" and rectangle(row.get("bbox")):
            by_page[row["page_number"]].append(row["bbox"])
    groups = defaultdict(list)
    classes = {c["group_id"]:c["evidence_class"] for c in payload.get("classifications",[])}
    for g in payload["visual_groups"]:
        if classes.get(g["group_id"]) == "object_evidence" and rectangle(g.get("bbox")):
            groups[g["page_number"]].append(g)
    audit = []
    for page, views in groups.items():
        f = frames.get(page,{})
        rv, fu = f.get("review_dimensions"), f.get("fusion_dimensions")
        if not rv or not fu or rv == fu or len(views)<2:
            continue
        ratios = (fu["width"]/rv["width"], fu["height"]/rv["height"])*2
        def scaled(box):
            from agents.detection_shared_sources import KEYS
            return {k:round(box[k]*ratio) for k,ratio in zip(KEYS,ratios)}
        def matches(box):
            result = []
            for idx, other in enumerate(by_page[page]):
                a,b = rectangle(box), rectangle(other)
                inter = overlap(a,b)
                result.append((inter/(area(a)+area(b)-inter),idx))
            return sorted(result,reverse=True)
        refs = []
        for view in views:
            if not rectangle(view.get("core_bbox")):
                break
            old,new = matches(view["bbox"]),matches(scaled(view["bbox"]))
            if not new or new[0][0]<.70 or old[0][0]>.35 or (len(new)>1 and new[1][0]>.40):
                break
            refs.append(new[0][1])
        if len(refs)!=len(views) or len(set(refs))!=len(refs):
            continue
        for view in views:
            for key in ("bbox","core_bbox"):
                view[key] = scaled(view[key])
        audit.append({"page":page,"views":[g["group_id"] for g in views],"basis":"review_to_fusion_unique_graphics"})
    return audit
