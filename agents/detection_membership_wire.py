"""Plan the complete Membership input and preserve document-scoped references."""

from copy import deepcopy
import json


CONTEXT_TOKENS = 1_000_000
COUNT_AT = CONTEXT_TOKENS * 80 // 100
MAX_RESPONSE_TOKENS = 128_000
STREAM_FLAG_BYTES = len(b',"stream":true')


# Direct Claude API only. Do not apply one model's limits to a different model.
# https://platform.claude.com/docs/en/models/haiku-5-5/overview
# https://platform.claude.com/docs/en/build-with-claude/vision
def check_membership_capacity(model, *, images=0, input_tokens=None, output_tokens=0, body_bytes=None):
    """Retain all evidence. Report a known provider overflow before generation."""
    if model != "claude-haiku-5-5":
        return
    if images > 600:
        raise ValueError(f"Membership has {images} images. {model} accepts up to 600 per request.")
    if input_tokens is not None and input_tokens + output_tokens > CONTEXT_TOKENS:
        raise ValueError(
            f"Membership needs {input_tokens} input and {output_tokens} reserved output tokens. "
            f"The {model} context window is 1000000 tokens."
        )
    if body_bytes is not None and body_bytes > 128 * 1024 * 1024:
        raise ValueError(f"Membership request is {body_bytes} bytes. The Claude API limit is 128 MB.")


def membership_image_sizes(crops, crop_audit, page_audit):
    """Reuse the encoded raster sizes, including reference plans. Never decode images for counting."""
    sizes = [row["overview_size"] for row in page_audit if row.get("overview_size")]
    dimensions = {row["group_id"]: row.get("crop_dimensions") or {} for row in crop_audit}
    for crop in crops:
        size = dimensions.get(crop["group_id"], {})
        sizes.append((size.get("width"), size.get("height")))
    return sizes


def measure_membership_input(wire, sizes):
    """Measure the final SDK request. Base64 from our encoder needs no JSON escaping."""
    messages = []
    images = encoded = 0
    for message in wire["messages"]:
        content = []
        for block in message["content"]:
            if block["type"] == "image":
                images += 1
                source = block["source"]
                encoded += len(source["data"])
                block = {**block, "source": {**source, "data": ""}}
            content.append(block)
        messages.append({**message, "content": content})
    envelope = {**wire, "messages": messages, "stream": True}
    metadata = len(json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode())
    body_bytes = metadata + encoded
    check_membership_capacity(wire["model"], images=images, body_bytes=body_bytes)
    patches = None
    if (len(sizes) == images and all(
        isinstance(size, (tuple, list)) and len(size) == 2
        and all(isinstance(axis, int) and axis > 0 for axis in size) for size in sizes
    )):
        patches = sum(((w + 27) // 28) * ((h + 27) // 28) for w, h in sizes)
    # Calibrate reporting independently of the conservative byte-based count trigger.
    return dict(image_count=images, stream_body_bytes=body_bytes, metadata_bytes=metadata,
                visual_patches=patches,
                local_input_estimate=(45 * metadata + 99) // 100 + patches if patches is not None else None,
                routing_upper_bound=metadata + patches if patches is not None else None)


def needs_membership_count(model, estimate, reserve):
    return model != "claude-haiku-5-5" or estimate is None or estimate + reserve >= COUNT_AT


def membership_retry_budget(initial, count):
    """Retry once only if a larger reply can fit the remaining context."""
    budget = min(initial * 2, MAX_RESPONSE_TOKENS)
    if count is not None:
        budget = min(budget, CONTEXT_TOKENS - count)
    return budget if budget > initial else None


def compact_membership_reference_enums(schema):
    """Return a wire schema and the exact allowed IDs for each relaxed field."""
    wire = deepcopy(schema)
    allowed = {}

    def visit(node, path):
        options = node.get("enum", [])
        if (path[-2:] == ("source_fact_ids", None) and node.get("type") == "string"
                and len(options) >= 96 and all(isinstance(value, str) for value in options)):
            allowed[path] = frozenset(options)
            del node["enum"]
        for field, child in node.get("properties", {}).items():
            visit(child, (*path, field))
        if isinstance(node.get("items"), dict):
            visit(node["items"], (*path, None))

    visit(wire, ())
    return wire, allowed


def validate_compact_membership_references(payload, allowed):
    """Reject any returned reference outside its original field-specific enum."""
    def values(item, path):
        if not path:
            yield item
        elif path[0] is None and isinstance(item, list):
            for child in item:
                yield from values(child, path[1:])
        elif isinstance(item, dict) and path[0] in item:
            yield from values(item[path[0]], path[1:])

    for path, permitted in allowed.items():
        if any(not isinstance(value, str) or value not in permitted for value in values(payload, path)):
            field = ".".join(segment for segment in path if segment is not None)
            raise ValueError(f"Membership returned an unauthorized reference in {field}")


def isolate_invalid_pair_references(payload, allowed):
    """Validate focused pairs independently. Keep the row index for the caller's audit."""
    rejected = []
    for index, row in enumerate(payload["same_page_witnesses"]):
        try:
            validate_compact_membership_references({"same_page_witnesses": [row]}, allowed)
        except ValueError:
            rejected.append(index)
            row.update(source_fact_ids=[], topology="", geometry="", verdict="unresolved")
    return rejected


def isolate_invalid_hypothesis_evidence(payload, allowed, *, view_pages=None, facts=None):
    """Quarantine unsupported assertions before they can produce any merge edges."""
    path = ("object_hypotheses", None, "evidence", None, "source_fact_ids", None)
    permitted = allowed.get(path)
    if permitted is None and view_pages is None:
        return []
    rejected = []
    kept = []
    for index, hypothesis in enumerate(payload.get("object_hypotheses", [])):
        evidence = []
        issues = []
        members = hypothesis.get("group_ids", [])
        for offset, row in enumerate(hypothesis["evidence"]):
            eligible_views = set(members)
            witness = row.get("structural_witness") or {}
            if witness.get("witness_view_id") in (view_pages or {}):
                eligible_views.add(witness["witness_view_id"])
            pages = {(view_pages or {}).get(view) for view in eligible_views} - {None}
            invalid = []
            for ref in row.get("source_fact_ids", []):
                if not isinstance(ref, str) or (permitted is not None and ref not in permitted):
                    invalid.append(ref)
                elif view_pages is not None and ref.startswith("registry_view:"):
                    if ref.removeprefix("registry_view:") not in eligible_views:
                        invalid.append(ref)
                elif pages and ref in (facts or {}):
                    fact = facts[ref]
                    if fact.get("page_number") not in pages or (
                        fact.get("visual_group_id") in view_pages and fact["visual_group_id"] not in eligible_views
                    ):
                        invalid.append(ref)
            if invalid:
                issues.append({"evidence_index": offset, "invalid_ids": [str(ref)[:120] for ref in invalid]})
            else:
                evidence.append(row)
        if not issues:
            kept.append(hypothesis)
            continue
        # Never keep members whose only connection was the rejected proof.
        # Remaining assertions go through the ordinary semantic and graph checks.
        members = hypothesis["group_ids"]
        supported = {value for row in evidence for value in (
            row.get("group_id_a"), row.get("group_id_b"),
            *(ref.removeprefix("registry_view:") for ref in row.get("source_fact_ids", [])),
        ) if value in members}
        remaining = [member for member in members if member in supported]
        usable = bool(evidence) and (len(members) == 2 or len(remaining) >= 2)
        if usable:
            kept.append({**hypothesis, "group_ids": members if len(members) == 2 else remaining,
                         "evidence": evidence})
        rejected.append({"hypothesis_index": index, "group_ids": members, "issues": issues,
                         "retained_assertions": len(evidence) if usable else 0})
    if rejected:
        payload["object_hypotheses"] = kept
    return rejected
