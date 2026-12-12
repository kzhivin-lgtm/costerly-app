"""Compact the provider grammar while preserving exact document-scoped references."""

from copy import deepcopy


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
