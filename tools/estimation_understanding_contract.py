"""Exact object/view identity on the Understanding response boundary."""
from copy import deepcopy
from use_cases.estimation_requirements import requirement_schema


def canonical_projection(value,allowed):
    aliases={"Axonometric":"Axonometric view"}
    result=aliases.get(value,value)
    if result not in allowed:
        raise ValueError("Unknown projection type")
    return result


def _object(fields):
    return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}


def response_schema(views,objects,projections,roles,surface_limit,*,finishes,source_refs=None):
    text={"type":"string"}
    nullable={"anyOf":[text,{"type":"null"}]}
    view={"type":"string","enum":sorted(views)}
    role={"type":"string","enum":sorted(roles)}
    bbox={"type":"array","items":{"type":"number"},"minItems":4,"maxItems":4}
    fields={"name":text,"description":text,"characteristics":{"type":"array","items":text},
            "source_requirements":requirement_schema()}
    if finishes:
        fields["worktop_cutouts"]={"type":"array","items":_object({
            "view_id":view,"bbox_px":bbox,"fixture":{"type":"string","enum":["sink","cooktop","unknown"]},
            "surface":{"type":"string","enum":["main_worktop","contrasting_end","unknown"]}})}
        fields["finish_surfaces"]={"type":"array","maxItems":surface_limit,"items":_object({
            "role":role,"view_id":view,"bbox_crop_1000":bbox,"finish":{"type":"string","enum":["wood_grain","plain","unclear","solid_wood"]},
            "finish_group":text,"evidence":text,"source_ref":nullable,"source_quote":nullable})}
        fields["wood_grain"]={"type":"array","items":_object({
            "role":role,"view_id":view,"finish_group":text,"material":{"type":"string","enum":["veneered_mdf","solid_wood"]},
            "source_ref":nullable,"source_quote":nullable})}
    # Reuse one definition rather than expanding the entire manufacturing
    # contract for each object. Identity keys remain exact and mandatory.
    result=_object({"islands":_object({vid:{"type":"string","enum":sorted(projections)} for vid in views}),
                    "understanding":_object({oid:{"$ref":"#/$defs/object_understanding"} for oid in objects})})
    result["$defs"]={"object_understanding":_object(fields)}
    if source_refs is not None:
        result["$defs"] = {}
        for index, oid in enumerate(objects):
            owned = deepcopy(fields)
            refs = sorted(source_refs.get(oid, ()))
            if refs:
                owned["source_requirements"]["items"]["properties"]["source_ref"]["enum"] = refs
            else:
                owned["source_requirements"]["maxItems"] = 0
            definition = f"object_{index}"
            result["$defs"][definition] = _object(owned)
            result["properties"]["understanding"]["properties"][oid] = {"$ref": "#/$defs/" + definition}
    return result
