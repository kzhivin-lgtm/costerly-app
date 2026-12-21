"""Shared source identities, exact references and owned immutable citations.

Code owns identities. Callers supply their bounded evidence/alias scope; no
Detection membership or manufacturing rules live here.
"""
from hashlib import sha256
import json
import re
from typing import Any

MAX_QUOTE_BLOCKS = 3
_V5_BRACKETED_SOURCE_FACT_ID_RE = re.compile(r"^\[([^\[\]]+)\]$")


def source_fact_token(index):
    return f"SF{index:05d}"


def dimension_token(view_id, index, *, namespace):
    """Issue a short reference in an explicit inventory namespace.

    The source and coordinate readers enumerate different observations. Their
    local indices must never create the same reference in the shared registry.
    Keep the source spelling for historical compatibility.
    """
    prefixes = {"source": "D", "coordinate": "CD"}
    if namespace not in prefixes:
        raise ValueError("Unknown dimension inventory namespace")
    return f"{view_id}-{prefixes[namespace]}{index:03d}"


def ocr_source_ref(event_id, page_number, prefix, index):
    return f"ocr:{event_id}:p{page_number}:{prefix}{index:04d}"


def view_ocr_source_ref(event_id, page_number, fact_id):
    return f"ocr:{event_id}:p{page_number}:view-{fact_id}"


def source_ledger(inputs, object_ids):
    ledger = {oid: {} for oid in object_ids}
    for row in inputs:
        data = row["input_payload"]
        oid = data["object"]["object_id"]
        if oid not in ledger:
            continue
        for block in (*data["evidence"].get("ocr_blocks", ()), *data["evidence"].get("ocr_literal_items", ())):
            ref, text = block.get("block_ref"), block.get("text")
            if not ref or not isinstance(text, str) or not text.strip():
                continue
            prior = ledger[oid].get(ref)
            if prior is not None and prior != text:
                raise ValueError("Conflicting immutable OCR block reference")
            ledger[oid][ref] = text
    return ledger



def _quote_tokens(text):
    # Keep every word, number, decimal and arithmetic sign. Only typography,
    # whitespace and sentence punctuation are ignored, never semantic words.
    # Markdown list prefixes are layout, not minus signs in a measurement.
    text = re.sub(r"(?m)^\s*[-*•]\s+(?=[—–]?\s*[^\d\s])", "", text)
    return " ".join(re.findall(r"\d+(?:[.,]\d+)?|[-+×*]|[^\W\d_]+", text, re.UNICODE))



def _source_quote_binding(quote, supplied_ref, evidence):
    if quote in evidence[supplied_ref]:
        return supplied_ref, None
    wanted = _quote_tokens(quote)
    if not wanted:
        raise ValueError("Requirement must quote bounded immutable source text")
    blocks = list(evidence.items())
    matches = {}
    for start in range(len(blocks)):
        window = []
        for ref, text in blocks[start:start + MAX_QUOTE_BLOCKS]:
            if window and ref.rsplit(":", 1)[0] != window[0][0].rsplit(":", 1)[0]:
                break  # Never concatenate another page/document or object.
            window.append((ref, text, _quote_tokens(text)))
            joined = " ".join(row[2] for row in window)
            offset = 0
            while (index := joined.find(wanted, offset)) >= 0:
                end = index + len(wanted)
                # Tokens must be complete: 20 cannot prove 120 or 20.5.
                if (index == 0 or joined[index-1] == " ") and (end == len(joined) or joined[end] == " "):
                    cursor = 0; touched = []
                    for owner, literal, canonical in window:
                        if cursor < end and cursor + len(canonical) > index:
                            touched.append((owner, literal, max(0, index-cursor), min(len(canonical), end-cursor)))
                        cursor += len(canonical) + 1
                    key = tuple((owner, a, b) for owner, literal, a, b in touched)
                    matches[key] = touched
                offset = index + 1
    if len(matches) != 1:
        raise ValueError("Requirement must quote bounded immutable source text")
    matched = next(iter(matches.values()))
    return matched[0][0], {"basis":"unique_owned_source_tokens", "supplied_source_ref":supplied_ref,
        "max_blocks":MAX_QUOTE_BLOCKS,
        "blocks":[{"source_ref":ref,"source_text":text} for ref,text,a,b in matched]}



def restore_detection_membership_view_ids(payload: Any, aliases: dict[str, str]) -> Any:
    """Restore fixed Discovery IDs in the JSON returned to the compiler."""
    names = {alias: view_id for view_id, alias in aliases.items()}
    names.update({f"registry_view:{alias}": f"registry_view:{view_id}" for view_id, alias in aliases.items()})
    names.update({f"{alias}:registry_view": f"registry_view:{view_id}" for view_id, alias in aliases.items()})

    def restore(value: Any) -> Any:
        if isinstance(value, str):
            return names.get(value, value)
        if isinstance(value, list):
            return [restore(item) for item in value]
        if isinstance(value, dict):
            return {key: restore(item) for key, item in value.items()}
        return value

    return restore(payload)



def _canonical_detection_v5_source_fact_ids(
    cited_ids: list[str],
    *,
    known_source_ids: set[str],
) -> tuple[list[str], list[dict[str, str]]]:
    """Resolve only mechanical variants of an already registered source."""
    canonical_ids: list[str] = []
    normalizations: list[dict[str, str]] = []
    for cited_id in cited_ids:
        canonical_id = cited_id
        if cited_id not in known_source_ids:
            match = _V5_BRACKETED_SOURCE_FACT_ID_RE.fullmatch(cited_id)
            if match and match.group(1) in known_source_ids:
                canonical_id = match.group(1)
                reason = "known_source_id_display_wrapper"
            else:
                # A visual View ID is a separate token. The runtime generates
                # the actual provenance key and recognizes old reversed spellings.
                identifier = cited_id.removesuffix(":registry_view")
                visual_source = f"registry_view:{identifier}"
                if visual_source in known_source_ids:
                    canonical_id = visual_source
                    reason = "known_view_id_to_registry_source"
            if canonical_id != cited_id:
                normalizations.append({
                    "original_source_fact_id": cited_id,
                    "canonical_source_fact_id": canonical_id,
                    "reason": reason,
                })
        canonical_ids.append(canonical_id)
    return sorted(set(canonical_ids)), normalizations



def normalize_source_fields(obj, evidence, aliases, fields):
    for field in fields:
        rows = obj.get(field)
        if not isinstance(rows, list):
            continue
        for row in rows:
            ref = row.get("source_ref") if isinstance(row, dict) else None
            if not isinstance(ref, str) or ref in evidence:
                continue
            canonical_ref = resolve_reference(ref, evidence, aliases)
            if canonical_ref in evidence:
                row["source_ref"] = canonical_ref



def resolve_reference(raw_ref, known_ids, aliases=None):
    """Resolve a code-issued token in the caller's scope, never a fuzzy ID guess."""
    if raw_ref in known_ids:
        return raw_ref
    candidate = (aliases or {}).get(raw_ref)
    if candidate in known_ids:
        return candidate
    canonical, _ = _canonical_detection_v5_source_fact_ids([raw_ref], known_source_ids=set(known_ids))
    return canonical[0] if len(canonical) == 1 and canonical[0] in known_ids else None


def resolve_measurement_reference(ref, quote, physical_mm, object_id, anchors):
    from use_cases.cycle_facts.units import same_measurement_text
    key = ref.removeprefix('dimension:')
    direct = anchors.get(key)
    if direct and direct.get('object_id') == object_id and same_measurement_text(direct.get('label'), quote) and direct.get('value_mm') == physical_mm:
        return direct
    matches = {(a.get('view_id'), tuple(a.get('source_refs', ())), a.get('property')): a for a in anchors.values()
               if a.get('object_id') == object_id and ref in (*a.get('aliases', ()),*a.get('source_aliases', ()))
               and same_measurement_text(a.get('label'), quote) and a.get('value_mm') == physical_mm}
    return next(iter(matches.values())) if len(matches) == 1 else None
