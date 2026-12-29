"""Classify a frozen island inventory. Only Python can issue IDs or update types."""
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from io import BytesIO
from time import perf_counter

from PIL import Image, ImageFont, ImageOps

from agents.detection_coordinates import PixelMap, encode_image, model_size
from agents.island_checks import FIELD
from agents.island_discovery import image_block, plan, unique_fields
from agents.island_inventory import ROOT, area, contract, intersection, pack
from config import CLAUDE_HAIKU_MODEL
from observability import model_calls

STRIP = 32
FONT = ROOT.parent / "assets/fonts/proposal/SpaceGrotesk-600.ttf"
TEXT_BLOCKS = frozenset("title_block sheet_index legend cover specification_table text_notes heading".split())
VIEW_CAPTION = re.compile(
    r"(?i)\b(?:plan|view|elevation|section|план|вид|фасад|разрез|сечение|מבט|חתך|חזית|תכנית|תוכנית)\b"
    r"|\b([^\W\d_])\s*[-–‐‑]\s*\1\b"
)


def supported_stamp(view, readings):
    """Require independent OCR evidence before preserving a provisional stamp."""
    if view["t"] != "title_block":
        return False
    fields = set()
    for row in readings:
        q = row.get("box")
        if q and intersection(view["bbox"], q) == area(q):
            fields.update(m.casefold() for m in FIELD.findall(row.get("text") or ""))
            if len(fields) >= 2:
                return True
    return False


@lru_cache
def font_at(size):
    return ImageFont.truetype(str(FONT), size)


def stamp(photo, key):
    """Append a label below the crop, keeping its origin and all its pixels."""
    with Image.open(BytesIO(photo)) as image:
        w, h = image.size
        for pt in range(23, 10, -1):
            font = font_at(pt)
            if font.getlength(key) <= w - 6:
                break
        mask = font.getmask(key, mode="L")
        dw, dh = mask.size
        width = max(w, dw + 6)
        result = Image.new("RGB", (width, h + STRIP), (247,) * 3)
        result.paste(image, (0, 0))
        ink = Image.frombytes("L", mask.size, bytes(mask)).point(lambda x: min(247, 255 - x))
        result.paste(ink, ((width - dw) // 2, h + (STRIP - dh) // 2))
    data = BytesIO()
    result.save(data, "PNG", compress_level=4)
    return data.getvalue(), result.size


def margin_text(view, readings, transform, origin, resize):
    """Local caption candidates in crop pixels. Never change the OCR record or view."""
    outer, core = view["bbox"], view["core_bbox"]
    if view["t"] in TEXT_BLOCKS:
        return []
    x, y = origin
    rows = []
    for row in readings:
        box = row.get("box")
        if not box or not (size := area(box)):
            continue
        if intersection(outer, box) != size:
            continue
        text = " ".join((row.get("text") or "").split())
        if sum(ch.isalpha() for ch in text) < 2:
            continue
        # Exclude strings too long for their line, in either orientation.
        width, height = box[2] - box[0], box[3] - box[1]
        if intersection(core, box) == size:
            # A tight core can also contain the printed caption. Use the line
            # thickness so portrait and landscape labels have the same reach.
            edge = min(abs(a-b) for a, b in zip(core, box))
            if edge > 4 * min(width, height) or len(text.split()) > 6 or not VIEW_CAPTION.search(text):
                continue
        if len(text.replace(" ", "")) * min(width, height) > 4 * max(width, height):
            continue
        a, b, c, d = transform.box(box, enclosing=True)
        local = resize.box([a-x, b-y, c-x, d-y], enclosing=True)
        if local and [text, local] not in rows:
            rows.append([text, local])
    return sorted(rows, key=lambda row: (row[1][1], row[1][0]))


def crops(indexed, pages, images):
    by_page = defaultdict(list)
    for key, view in indexed.items():
        by_page[view["p"]].append((key, view))
    for p in sorted(by_page):
        with Image.open(BytesIO(images[p - 1])) as src:
            pic = ImageOps.exif_transpose(src)
            transform = PixelMap(pages[p]["size"], pic.size)
            for key, view in by_page[p]:
                x, y, r, d = transform.box(view["bbox"], enclosing=True)
                tile = pic.crop((x, y, r, d))
                size = model_size(tile.size, high_resolution=False)
                # Reserve the number band on very tall islands.
                if size[1] + STRIP > 1568:
                    size = max(1, round(size[0] * (1568 - STRIP) / size[1])), 1568 - STRIP
                u, z, w, h = transform.box(view["core_bbox"], enclosing=True)
                resize = PixelMap(tile.size, size)
                core = resize.box([u-x, z-y, w-x, h-y], enclosing=True)
                meta = dict(sheet=p, crop_size=size, core_in_crop=core)
                labels = margin_text(view, pages[p].get("ev", ()), transform, (x, y), resize)
                if labels:
                    meta["margin_text"] = labels
                yield key, meta, encode_image(tile, size)


def numbered_crop(source, number):
    """Use one batch-local integer in the image and metadata. The key stays in Python."""
    key, meta, photo = source
    data, actual = stamp(photo, str(number))
    return dict(p=meta["sheet"], key=key, text=pack(dict(n=number, **meta)), images=[data], sizes=[actual])


def decode(raw, keys, audit):
    """Only a unique, valid number may change the type of its corresponding crop."""
    payload = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(payload, dict) or set(payload) != {"rows"} or not isinstance(payload["rows"], list):
        raise ValueError("invalid_structure")
    types = contract()[1]["$defs"]["island"]["properties"]["t"]["enum"]
    slots = {}
    duplicates = set()
    invalid = set()
    unbound = 0
    for row in payload["rows"]:
        if not isinstance(row, list) or not row or type(row[0]) is not int or not 1 <= row[0] <= len(keys):
            unbound += 1
            continue
        n = row[0]
        if n in slots:
            duplicates.add(n)
        if len(row) != 2 or row[1] not in types:
            invalid.add(n)
        slots[n] = row[1] if len(row) == 2 else None
    missing = set(range(1, len(keys) + 1)) - slots.keys()
    audit.update(returned=len(payload["rows"]), duplicate_numbers=sorted(duplicates),
                 invalid_numbers=sorted(invalid), missing_numbers=sorted(missing), unbound_rows=unbound)
    return {keys[n-1]: t for n, t in slots.items() if n not in duplicates and n not in invalid}


@model_calls.operation("island_classification")
def send(number, batch, prompt, schema, stream, audit):
    from agents import anthropic_adapter as adapter

    pages = sorted({row["p"] for row in batch})
    prompt = prompt.replace("{count}", str(len(batch)))
    model_calls.bind(stage="island_classification", pages=pages, batch=number, attempt=1)
    content = []
    for row in batch:
        content.extend([dict(type="text", text=row["text"]), image_block(row["images"][0])])
    response, diag = stream(
        adapter.get_anthropic_client(), model=CLAUDE_HAIKU_MODEL, max_tokens=4096,
        thinking={"type": "disabled"}, system=[dict(type="text", text=prompt)],
        messages=[{"role": "user", "content": content}],
        output_config={"format": {"type": "json_schema", "schema": schema}},
    )
    receipt = adapter.summarize_detection_provider_call(
        response=response, diagnostics=diag, requested_model=CLAUDE_HAIKU_MODEL,
        prompt_characters=len(prompt), context_characters=sum(len(row["text"]) for row in batch),
        image_count=len(batch), image_bytes=sum(len(row["images"][0]) for row in batch),
    )
    receipt.update(batch=number, page_numbers=pages, attempt=1)
    audit["receipt"] = receipt
    audit["finished"] = diag.get("request_finished_at")
    if response.stop_reason != "end_turn":
        raise ValueError("incomplete_response")
    return decode(adapter.extract_text_from_claude_response(response), [row["key"] for row in batch], audit)


def classify_islands(indexed, pages, images, stream, report):
    """Apply unambiguous answers and keep provisional types for the remaining islands."""
    started = perf_counter()
    info = report["classification"] = dict(
        status="fallback", original_types={k: v["t"] for k, v in indexed.items()}, batches=[],
    )
    calls = report["classification_calls"] = []
    try:
        prompt = (ROOT / "prompts/detection_island_classification.md").read_text().strip()
        schema = json.loads((ROOT / "schemas/island_classification.json").read_text())
        batches = list(plan(crops(indexed, pages, images), len(prompt) + len(pack(schema)),
                            prepare_row=numbered_crop))
        info["prepare_ms"] = round((perf_counter() - started) * 1000)
        audits = [dict(batch=i, count=len(batch)) for i, batch in enumerate(batches, 1)]

        def run(pair):
            audit, batch = pair
            begin = perf_counter()
            try:
                return send(audit["batch"], batch, prompt, schema, stream, audit)
            except Exception as exc:
                audit.update(model_calls.failure(exc))
                if type(exc) is ValueError and str(exc).isidentifier():
                    audit["reason"] = str(exc)
                return {}
            finally:
                audit["duration_ms"] = round((perf_counter() - begin) * 1000)

        jobs = list(zip(audits, batches, strict=True))
        if len(jobs) > 1:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(model_calls.inherit(run), jobs))
        else:
            results = list(map(run, jobs))
        for audit in audits:
            if "receipt" in audit:
                calls.append(audit.pop("receipt"))
            if end := audit.pop("finished", None):
                report["finished"] = max(end, report.get("finished") or end)
        info["batches"] = audits
        labels = {k: t for result in results for k, t in result.items()}
        info["fallback_ids"] = [k for k in indexed if k not in labels]
        if labels:
            kept = [
                k for k, t in labels.items()
                if t != "title_block" and supported_stamp(indexed[k], pages[indexed[k]["p"]].get("ev", ()))
            ]
            for key in kept:
                labels[key] = "title_block"
            info["kept_title_blocks"] = kept
            evidence_start = perf_counter()
            try:
                from agents.island_classification_evidence import corrections
                changes = corrections(indexed, labels, pages, batches)
                labels.update({row["id"]: row["after"] for row in changes})
                for row in changes:
                    if row.get("removed_detail"):
                        view = indexed[row["id"]]
                        view.pop("mods", None)
                        view.pop("detail_parent", None)
                info["evidence_corrections"] = changes
            except Exception as exc:
                # Local evidence is optional. Keep valid Classification rows on failure.
                info["evidence_error"] = model_calls.failure(exc)
            info["evidence_ms"] = round((perf_counter() - evidence_start) * 1000)
            info.update(status="partial" if info["fallback_ids"] else "applied",
                        changed=sum(indexed[k]["t"] != t for k, t in labels.items()))
            return {**info["original_types"], **labels}
    except Exception as exc:
        info.update(model_calls.failure(exc))
    finally:
        info["duration_ms"] = round((perf_counter() - started) * 1000)
        model_calls.event("island_classification_outcome", error=info["status"] != "applied",
                          islands=len(indexed), calls=len(calls), **{k: v for k, v in info.items()
                                                                   if k != "original_types"})
    return {}
