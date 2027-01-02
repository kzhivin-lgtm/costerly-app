"""Lossless short replies at the model boundary. Domain code uses the original names."""
from __future__ import annotations

import json
from copy import copy
from string import ascii_letters

from agents import detection_version

_INSTRUCTION = (
    "Return compact JSON only. The output schema specifies the response format. "
    "Use its short keys and fixed column order. Keep every requested value and ID."
)
# Older calls describe JSON only in the prompt. Their rows may have optional
# keys, so only combine records that actually have the same fields.
_FREE = (
    "Return minified JSON only. For each list of objects with identical fields "
    'return {"@":["field1","field2"],"=":[[value1,value2],...]} instead of the list. '
    "Give field names once. Keep all values, order and IDs. Leave other lists unchanged."
)


def _describe(schema, guide):
    return {**schema, "description": " ".join(filter(None, (schema.get("description"), guide)))}


def layout(schema, *, nested=False):
    """Compile a provider schema and its inverse together, without changing the input."""
    if schema.get("type") == "array":
        item, inverse = layout(schema["items"], nested=True)
        return {**schema, "items": item}, [inverse]
    columns = schema.get("properties")
    if not columns:
        return schema, None

    # A homogeneous fixed row (including a box) needs no repeated keys.
    # Mixed types, enums and optional fields retain their per-field grammar.
    required = schema.get("required", [])
    first = next(iter(columns.values()))
    if (nested and schema.get("type") == "object" and set(required) == set(columns)
            and first.get("type") in ("integer", "number", "string", "boolean")
            and all(cell == first for cell in columns.values())):
        row = {"type": "array", "items": first}
        if "description" in schema:
            row["description"] = schema["description"]
        return _describe(row, "Exact row [" + ",".join(columns) + "]."), tuple(columns)

    # A section name occurs once. Keeping it also preserves truncation diagnostics.
    aliases = {}
    props = {}
    inverse = {}
    letters = (c for c in ascii_letters if c not in columns)
    for name, field in columns.items():
        # Keep Ownership links as named objects. A variable-length string array
        # cannot enforce the four required properties during structured decoding.
        if name == "source_links":
            child, decode = field, None
        else:
            child, decode = layout(field, nested=True)
        section = not nested and field.get("type") in ("array", "object")
        key = name if section or len(name) <= 1 else next(letters, name)
        aliases[name] = key
        # A view-only model citation is expanded into the existing internal evidence ledger.
        view_only = name == "source_fact_ids" and child.get("description") == "view_ids"
        props[key] = _describe(child, name) if key != name and not view_only else child
        inverse[key] = (name, decode)
    result = {**schema, "properties": props}
    if "required" in schema:
        result["required"] = [aliases[name] for name in required]
    return result, inverse


def expand(value, inverse):
    """Expand only known transport fields. Preserve optional omissions and nulls."""
    if isinstance(inverse, tuple) and isinstance(value, list):
        return dict(zip(inverse, value, strict=True))
    if isinstance(inverse, list) and isinstance(value, list):
        return [expand(v, inverse[0]) for v in value]
    if isinstance(inverse, dict) and isinstance(value, dict):
        result = {}
        for key, cell in value.items():
            name, child = inverse.get(key, (key, None))
            if name in result:
                raise ValueError("Duplicate field in compact response")
            result[name] = expand(cell, child)
        return result
    return value


def _tables(value):
    if isinstance(value, list):
        return [_tables(v) for v in value]
    if not isinstance(value, dict):
        return value
    if set(value) == {"@", "="}:
        names, rows = value["@"], value["="]
        if (not isinstance(names, list) or not all(isinstance(k, str) for k in names)
                or len(set(names)) != len(names) or not isinstance(rows, list)
                or any(not isinstance(row, list) for row in rows)):
            raise ValueError("Invalid compact table")
        return [dict(zip(names, _tables(row), strict=True)) for row in rows]
    return {k: _tables(v) for k, v in value.items()}


def island_classification_schema(schema):
    props = schema.get("properties", {})
    if set(props) != {"rows"}:
        return False
    pair = props["rows"].get("items", {})
    choices = pair.get("items", {}).get("anyOf", [])
    return (pair.get("type") == "array" and len(choices) == 2
            and choices[0].get("type") == "integer" and "enum" in choices[1])


def membership_observation_schema(schema):
    """Identify the literal joint request across routing, transport and grammar handling."""
    props = schema.get("properties", {})
    if props and props.keys() <= {"sources", "group_decisions", "portions"}:
        fields = {"sources": {"source", "kind", "owners", "basis"},
                  "group_decisions": {"question_id", "decision", "basis"},
                  "portions": {"question_id", "parts"}}
        return all(set(spec.get("items", {}).get("properties", {})) == fields[k] for k, spec in props.items())
    if set(props) in ({"orders", "support_only", "uncertain"}, {"assignments", "uncertain"}):
        return True
    if set(props) == {"pair_decisions", "items", "unrelated", "review_required"}:
        # Keep the historical keyed control and the current array literal.
        return props["pair_decisions"].get("type") in {"object", "array"}
    return set(props) == {"answers", "issues"} and set(
        props["answers"].get("items", {}).get("properties", {})
    ) == {"task_id", "facts", "pair_refs"}


def prepare(request):
    """Return the exact request for both inference and token counting."""
    if not detection_version.DETECTION_1120:
        return request, None
    config = request.get("output_config") or {}
    fmt = config.get("format") or {}
    system = request.get("system") or ""
    if fmt.get("type") == "json_schema":
        schema = fmt["schema"]
        # Classification uses compact rows. Joint Membership needs its literal field
        # names in the prompt and the raw reply for duplicate-aware validation.
        if island_classification_schema(schema) or membership_observation_schema(schema):
            return request, None
        # Island contracts already use compact, literal page and zone keys.
        # Pass the raw reply to their duplicate-aware parser without re-encoding.
        if {"sheet", "island"} <= schema.get("$defs", {}).keys() and (
            "sheets" in schema["properties"] or "checks" in schema["properties"]
        ):
            return request, None
        schema, inverse = layout(schema)
        config = {**config, "format": {**fmt, "schema": schema}}
        request = {**request, "output_config": config}
        rule = _INSTRUCTION
    else:
        inverse, rule = "tables", _FREE
    if isinstance(system, str):
        system = system + "\n" + rule
    else:
        system = [*system, {"type": "text", "text": rule}]
    return {**request, "system": system}, inverse


def restore(response, inverse):
    """Keep incomplete responses intact for the existing cutoff and retry logic."""
    if inverse is None or getattr(response, "stop_reason", None) != "end_turn":
        return response
    blocks = getattr(response, "content", ()) or ()
    texts = [b.text for b in blocks if b.type == "text" and b.text]
    if not texts:
        return response
    try:
        wire = json.loads("\n".join(texts))
    except json.JSONDecodeError:
        return response
    data = _tables(wire) if inverse == "tables" else expand(wire, inverse)
    if data == wire:
        return response
    message = copy(response)
    content = []
    written = False
    for block in blocks:
        if block.type == "text":
            if written:
                continue
            block = copy(block)
            block.text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            written = True
        content.append(block)
    message.content = content
    return message
