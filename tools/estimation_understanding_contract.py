"""Exact object/view identity on the Understanding response boundary."""
from use_cases.estimation_requirements import requirement_schema


def canonical_projection(value,allowed):
    aliases={"Axonometric":"Axonometric view"}
    result=aliases.get(value,value)
    if result not in allowed:
        raise ValueError("Unknown projection type")
    return result


def _object(fields):
    return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}


def response_schema(views,objects,projections,roles,surface_limit,*,finishes,view_content=False):
    text={"type":"string"}
    nullable={"anyOf":[text,{"type":"null"}]}
    view={"type":"string","enum":sorted(views)}
    role={"type":"string","enum":sorted(roles)}
    bbox={"type":"array","items":{"type":"number"},"minItems":4,"maxItems":4}
    fields={"name":text,"description":text,"characteristics":{"type":"array","items":text},
            "source_requirements":requirement_schema()}
    if finishes:
        fields["wall_hung_casework"]={"type":"array","items":_object({
            "view_id":view,"bbox_crop_1000":bbox,"evidence":text})}
        fields["worktop_cutouts"]={"type":"array","items":_object({
            "view_id":view,"bbox_px":bbox,"fixture":{"type":"string","enum":["sink","cooktop","unknown"]},
            "surface":{"type":"string","enum":["main_worktop","contrasting_end","unknown"]}})}
        fields["finish_surfaces"]={"type":"array","maxItems":surface_limit,"items":_object({
            "role":role,"view_id":view,"bbox_crop_1000":bbox,"finish":{"type":"string","enum":["wood_grain","plain","unclear","solid_wood"]},
            "finish_group":text,"evidence":text,"source_ref":nullable,"source_quote":nullable})}
        fields["wood_grain"]={"type":"array","items":_object({
            "role":role,"view_id":view,"finish_group":text,"material":{"type":"string","enum":["veneered_mdf","solid_wood"]},
            "source_ref":nullable,"source_quote":nullable})}
    # Repeating both enums per ID exceeds the provider's compiled grammar limit.
    # Keep a single row definition and check exact ID coverage before binding.
    projection = {"type": "string", "enum": sorted(projections)}
    if view_content:
        from tools.estimation_view_roles import CONTENT
        row = _object({"view_id": view, "projection": projection,
                       "content": {"type": "string", "enum": list(CONTENT)}})
        layout = {"views": {"type": "array", "items": row}}
    else:
        layout = {"islands": _object({vid: projection for vid in views})}
    result = _object({**layout, "understanding": _object({
        oid: {"$ref": "#/$defs/object_understanding"} for oid in objects})})
    result["$defs"]={"object_understanding":_object(fields)}
    return result


def unpack_views(raw, views, projections):
    """Restore the two internal maps by ID, independent of response order."""
    from tools.estimation_view_roles import CONTENT
    if "views" not in raw:
        # Archived responses use maps. Never infer content from their position.
        if "islands" not in raw:
            raise ValueError("Missing Island Map views")
        return raw
    rows = raw["views"]
    if ("islands" in raw or "view_content" in raw or not isinstance(rows, list)
            or len(rows) != len(views)):
        raise ValueError("Expected one Island Map row per view")
    islands, content = {}, {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"view_id", "projection", "content"}:
            raise ValueError("Invalid Island Map row")
        vid = row["view_id"]
        if not isinstance(vid, str) or vid not in views or vid in islands:
            raise ValueError("Duplicate or foreign Island Map view")
        if (not isinstance(row["projection"], str) or row["projection"] not in projections
                or row["content"] not in CONTENT):
            raise ValueError("Invalid Island Map classification")
        islands[vid], content[vid] = row["projection"], row["content"]
    return {**{k: v for k, v in raw.items() if k != "views"},
            "islands": islands, "view_content": content}
