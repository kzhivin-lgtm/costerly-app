"""Delivery and evidence completeness. Interpretation confidence is a separate property."""
from agents.ocr_adapter import _annotation_dict
from agents.ocr_contract import OCR_PROFILE_ANNOTATED_PAGE
from agents.detection_page_fusion import valid, inside, center, compare_page
from agents.ocr_pair_fusion import project_readings
from agents.detection_version import VERSION


def annotation_state(image):
    if not isinstance(image, dict) or image.get("annotation_error"):
        return "malformed"
    if image.get("image_annotation") is None:
        return "missing"
    payload = _annotation_dict(image["image_annotation"])
    entries = (payload or {}).get("literal_items")
    if not isinstance(entries, list):
        return "malformed"
    for item in entries:
        if (not isinstance(item, dict) or not isinstance(item.get("text"), str)
                or not item["text"].strip() or "bbox_px" not in item):
            return "malformed"
        box = item["bbox_px"]
        if box is None:
            continue
        if not isinstance(box, dict):
            return "malformed"
        x,y,u,v = (box.get(k) for k in ("x1","y1","x2","y2"))
        if not all(type(z) is int for z in (x,y,u,v)) or not (0 <= x < u and 0 <= y < v):
            return "malformed"
        bounds = valid(image.get("source_bbox")) or valid(image)
        if not bounds or u > bounds[2]-bounds[0] or v > bounds[3]-bounds[1]:
            return "malformed"
    return "populated" if entries else "empty"


def page_status(number, package, google, comparison, is_pdf):
    source = {}
    profile = next((p for p in package.get("evidence",{}).get("page_profiles",[])
                    if p["page_number"] == number), {})
    metrics = profile.get("raw_metrics",{})
    info = profile.get("sources",{})
    if not is_pdf:
        source.update(pdf_text="not_applicable", pdf_graphics="not_applicable")
    else:
        text = info.get("native_text",{}).get("status")
        source['pdf_text'] = ("failed" if text!="succeeded" else
                              "complete" if metrics.get("native_text_span_count") else "absent")
        ok = (all(info.get(k,{}).get('status')=="succeeded"
                  for k in ("image_xobjects","form_xobjects","vector_summary"))
              and metrics.get("vector_summary_status")=="exact"
              and metrics.get("vector_cluster_status") in ("succeeded","not_needed")
              and metrics.get("form_xobject_inventory_truncated_count")==0)
        source["pdf_graphics"] = "complete" if ok else "partial" if profile else "failed"
    page = next((p for p in package.get("pages",[]) if p["page_number"] == number),None)
    images = []
    source["mistral"] = "failed"
    if page:
        for i, image in enumerate(page.get("images") or []):
            state = annotation_state(image)
            row = dict(index=i, status=state)
            if state == 'empty' and (box := valid(image)):
                reads = (comparison.get('google', []) +
                         list(package.get('coordinate_ocr',{}).get('readings',[])) +
                         list(package['evidence'].get('text_blocks',[])))
                row['check_readings'] = [r.get("reading_id") for r in reads if
                    r.get("page_number")==number and r.get("source")!="mistral_ocr" and
                    valid(r.get("bbox")) and inside(center(valid(r['bbox'])),box)]
            images.append(row)
        delivered = [r for a in package.get("ocr_delivery",{}).get("attempts",[])
                     for r in a.get("pages",[]) if r.get("page_number")==number and r.get("outcome")=="succeeded"]
        same = any(r.get('profile')==OCR_PROFILE_ANNOTATED_PAGE and
                   r.get('image_sha256') and r['image_sha256']==google.get('image_sha256') for r in delivered)
        source["mistral"] = ("complete" if same and page.get('image_inventory_present') and
                             all(r['status'] in ('empty','populated') for r in images) else "partial")
    source["google"] = ("complete" if google.get("provider_status") == "succeeded"
                         and google.get('response_ref') and not google.get('ledger_error')
                         else "partial" if google.get("response_ref") else "failed")
    rapid = package.get('coordinate_ocr') or {}
    source["rapidocr"] = ("complete" if number in rapid.get('pages_completed',[]) else
                          rapid.get('pages_unavailable',{}).get(number, 'failed'))
    compared = comparison.get('status')=='complete'
    ok = compared and all(s in ("complete","not_applicable","absent") for s in source.values())
    return dict(page_number=number, sources=source, annotations=images, compared=compared,
                ready_to_save=ok, unresolved=len(comparison.get("unresolved",())))


def discovery_google(rows):
    """Keep full Google lines and unmatched readings for the first Discovery call.

    Only suppress a word when the line reproduces the same sequence and pixel
    extent. Never collapse repeated occurrences by text or across pages/tiles.
    """
    from collections import defaultdict
    from agents.detection_page_fusion import union

    words = [r for r in rows if not r.get("derived_line") and not r.get("members")]
    starts = defaultdict(list)
    for i, word in enumerate(words):
        starts[(word.get("tile"), word["text"])].append(i)
    covered = set()
    for line in rows:
        if not line.get("derived_line") or not (box := valid(line.get("bbox"))):
            continue
        tokens = line["text"].split()
        if len(tokens) < 2:
            continue
        for i in starts.get((line.get("tile"), tokens[0]), ()):
            run = words[i:i+len(tokens)]
            if [r["text"] for r in run] != tokens:
                continue
            if any(r.get("tile") != line.get("tile") or not valid(r.get("bbox")) for r in run):
                continue
            if union([valid(r["bbox"]) for r in run]) == box:
                covered.update(r["reading_id"] for r in run)
                break
    return [{"reading_id": r["reading_id"], "text": r["text"], "bbox": r.get("bbox")}
            for r in rows if r["reading_id"] not in covered]


def primary_inputs(comparison, package):
    """Populate OCR evidence before Discovery, even when no objects are discovered."""
    from agents.ocr_adapter import ocr_page_dimensions
    from agents.detection_tables import table_cells
    from agents.detection_selection import select_working_evidence
    evidence = package.setdefault("evidence",{})
    sizes = ocr_page_dimensions(package)
    rapid = package.get("coordinate_ocr",{}).get("readings",[])
    expected = comparison.page_count or max([0, *sizes, *comparison.inputs])
    states, rows = [], {}
    by_page = {p["page_number"]:p for p in package.get("pages",[])}
    for number in range(1,expected+1):
        google = {}
        result = dict(page_number=number,status="missing_raster")
        projected = []
        readings = []
        if number in comparison.inputs:
            data, future = comparison.inputs[number]
            try:
                google, readings = future.result()
                size = sizes.get(number) or (google.get('raster_size') if not package.get('rendered_page_frames') else None)
                if not size:
                    projected=[dict(page_number=number,text=r["text"],bbox=None,source="google_page",
                                    coordinate_basis="unlocalized") for r in readings if r.get("text")]
                    raise ValueError("missing_page_frame")
                projected = project_readings('google','page',number,readings,size,google["raster_size"])
                projected, result = compare_page(number,data,size,evidence,projected,rapid)
                result["discovery_google"] = discovery_google(projected)
                result["table_cells"] = table_cells(by_page.get(number,{}),result,evidence,rapid)
                result["status"] = "complete"
            except Exception as exc:
                result.update(status="failed",error=type(exc).__name__)
                # A failed projection or comparison must not discard an independent
                # transcript. Do not claim coordinates for an unverified frame.
                if "discovery_google" not in result:
                    result["discovery_google"] = [
                        {"reading_id":f"p{number}:g{i}", "text":r["text"], "bbox":None}
                        for i,r in enumerate(readings or ())
                        if isinstance(r,dict) and isinstance(r.get("text"),str) and r["text"].strip()
                    ]
        evidence.setdefault("page_comparison",[]).append(result)
        rows[number] = projected
        states.append(page_status(number,package,google,result,comparison.file_name.lower().endswith(".pdf")))
    select_working_evidence(evidence)
    package["primary_ocr"] = dict(run_id=comparison.run_id, source_sha256=comparison.digest,
        detection_version=VERSION, expected_pages=expected, pages=states,
        ready_to_save=bool(states) and all(s["ready_to_save"] for s in states))
    return rows


def saved_coverage(primary, saved):
    pages = [dict(row, ocr_complete=bool(row['ready_to_save'] and saved)) for row in primary["pages"]]
    return dict(pages=pages, ocr_complete=bool(saved and primary["ready_to_save"]), saved=bool(saved))
