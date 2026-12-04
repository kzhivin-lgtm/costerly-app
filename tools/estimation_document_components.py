"""Source-bound component geometry, one physical component with several surfaces.

An additive Estimation stage, never a Detection regrouping or a free-form BOM.
Source observations, native footprints, dimensions and material requirements
remain distinct. Existing independently measured recipes keep priority.
"""
from copy import deepcopy
from anthropic import APIError
from hashlib import sha256
import json
from math import isfinite
import re

from use_cases.estimation_requirements import source_ledger, MAX_QUOTE
from use_cases.manufacturing_lexicon import normalize_hebrew

VERSION = "source_component_binding_v4"
MAX_CORRECTIVE_CALLS = 1
MAX_COMPONENTS = 64
MAX_SURFACES = 16
MAX_NOTES = 6
MAX_OBSERVATIONS = 8
ROLES = ("worktop", "fixed_open_shelf", "led_strip_run")
SOURCE_ROLES = {"worktop", "fixed_open_shelf", "lighting"}

def candidates(inventory, views):
    result = {}
    for oid, obj in inventory["objects"].items():
        for finding in obj["source_review_findings"]:
            source = finding["source"]
            if finding["role"] not in SOURCE_ROLES or not source.get("view_id") or not source.get("bbox_normalized"):
                continue
            if source["view_id"] not in views:
                raise ValueError("Source component has a foreign view")
            key = sha256(json.dumps([oid, finding["role"], source["view_id"], source["bbox_normalized"]]).encode()).hexdigest()[:20]
            result[key] = {"id":key, "object_id":oid, "role":finding["role"], "source":source}
        # Native plan footprints are candidates, not yet material/part facts.
        # Explicit worktop/shelf source requirements must support their use.
        for vid, view in views.items():
            if view["object_id"] != oid:
                continue
            from use_cases.estimation_v9_inventory import page_box
            projection=next((v["type"] for sheet in inventory["sheets"] for v in sheet["views"] if v["id"]==vid),None)
            if projection!="Top view":
                continue
            for contour in view.get("candidates", ()):
                key="native:"+vid+":"+contour["id"]
                result[key]={"id":key,"object_id":oid,"role":"native_footprint_candidate",
                    "source":{"view_id":vid,"page":view["page"],"candidate_id":contour["id"],
                              "bbox_normalized":page_box(contour["bbox"],view,size=(view["width"],view["height"]))}}
    return result


def schema():
    note={"axis":{"type":"string","enum":["length","width","thickness"]},
          "source_ref":{"type":"string"},"quote":{"type":"string","maxLength":MAX_QUOTE},
          "bbox_crop_1000":{"anyOf":[{"type":"array","items":{"type":"number"},"minItems":4,"maxItems":4},{"type":"null"}]},
          "number":{"type":"number","exclusiveMinimum":0},"unit":{"type":"string","enum":["mm","cm","m"]}}
    physical={"view_id":{"type":"string"},"bbox_crop_1000":{"type":"array","minItems":4,"maxItems":4,"items":{"type":"number","minimum":0,"maximum":1000}}}
    surface={"observation_ids":{"type":"array","minItems":1,"maxItems":MAX_OBSERVATIONS,"items":{"type":"string"}},
             "physical_source":{"type":"object","properties":physical,"required":list(physical),"additionalProperties":False},
             "dimension_notes":{"type":"array","maxItems":MAX_NOTES,"items":{"type":"object","properties":note,"required":list(note),"additionalProperties":False}}}
    component={"object_id":{"type":"string"},"role":{"type":"string","enum":list(ROLES)},
               "surfaces":{"type":"array","minItems":1,"maxItems":MAX_SURFACES,"items":{"type":"object","properties":surface,"required":list(surface),"additionalProperties":False}}}
    return {"type":"object","properties":{"components":{"type":"array","maxItems":MAX_COMPONENTS,
           "items":{"type":"object","properties":component,"required":list(component),"additionalProperties":False}}},
           "required":["components"],"additionalProperties":False}


def _note_dimensions(notes, oid, ids, observed, ledger, anchors):
    if not isinstance(notes,list) or len(notes)>MAX_NOTES:
        raise ValueError("Source dimension note limit exceeded")
    sizes,rejected={},[]
    for note in notes:
        if not isinstance(note,dict):
            rejected.append({"reason":"invalid_dimension_note","supplied":note});continue
        axis,ref,quote,value,unit=(note.get(k) for k in ("axis","source_ref","quote","number","unit"))
        valid=(axis in {"length","width","thickness"} and isinstance(ref,str)
               and isinstance(quote,str) and 0<len(quote)<=MAX_QUOTE
               and type(value) in (int,float) and isfinite(value) and value>0
               and unit in {"mm","cm","m"})
        box=note.get("bbox_crop_1000")
        vid=ref.removeprefix("image:") if valid and ref.startswith("image:") else None
        source_views={row["source"]["view_id"] for row in observed.values() if row["object_id"]==oid}
        image=(valid and vid in source_views and isinstance(box,list) and len(box)==4
               and all(type(n) in (int,float) and isfinite(n) and 0<=n<=1000 for n in box)
               and box[0]<box[2] and box[1]<box[3])
        existing=(valid and ref in ledger[oid] and quote in ledger[oid][ref])
        anchor=anchors.get(ref.removeprefix("dimension:")) if valid else None
        bound_anchor=(anchor and anchor["object_id"]==oid and anchor["view_id"] in source_views
                      and quote==anchor["label"] and value*{"mm":1,"cm":10,"m":1000}[unit]==anchor["value_mm"])
        if not (image or existing or bound_anchor):
            rejected.append({"reason":"unbound_component_dimension_note","supplied":deepcopy(note)});continue
        text=re.sub(r"(?<=\d)(?=[א-תa-z])"," ",normalize_hebrew(quote))
        units={"mm":r"(?<!\w)(?:mm|ממ)(?!\w)","cm":r"(?<!\w)(?:cm|סמ)(?!\w)","m":r"(?<!\w)(?:m|metres?|meters?|מטר|מטרים)(?!\w)"}
        numbers=[float(n.replace(',','.')) for n in re.findall(r"\d+(?:[.,]\d+)?",quote)]
        unit_anchors=[a for a in anchors.values() if a.get("object_id")==oid and a.get("view_id")==vid
                      and a.get("unit_basis") in {"mm","cm","m"} and a.get("value_mm",0)>0]
        calibrated_unit=(image and len({a["source_id"] for a in unit_anchors})>=2
                         and {a["unit_basis"] for a in unit_anchors}=={unit})
        factors={"mm":1,"cm":10,"m":1000}
        printed_units=[u for u,pattern in units.items() if re.search(pattern,text)]
        # The model may provide either the printed pair (46, cm) or its exact
        # normalization (460, mm). Both must prove the SAME physical length
        # from the quote. A bare number still requires same-view unit evidence.
        source_pairs=[]
        for source_unit,pattern in units.items():
            source_pairs.extend((float(m.group(1).replace(',', '.')),source_unit)
                for m in re.finditer(r"(?<![\d.])(\d+(?:[.,]\d+)?)\s*"+pattern,text))
        bare_number=bool(re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*",quote))
        if not source_pairs and not printed_units and image and bare_number and len({a["source_id"] for a in unit_anchors})>=2 and len({a["unit_basis"] for a in unit_anchors})==1:
            source_pairs=[(n,unit_anchors[0]["unit_basis"]) for n in numbers]
        physical_mm=value*factors[unit]
        proofs=[(n,u) for n,u in source_pairs if abs(n*factors[u]-physical_mm)<.01]
        if not bound_anchor and not proofs:
            rejected.append({"reason":"printed_number_or_explicit_unit_missing","supplied":deepcopy(note)});continue
        explicit_unit=bool(printed_units)
        calibrated_unit=bool(image and not printed_units and proofs)
        normalized_quote=(proofs[0] if proofs and proofs[0]!=(value,unit) else None)
        if image and axis=="thickness" and not re.search(r"עובי|thick|толщ",quote,re.I):
            rejected.append({"reason":"thickness_label_missing","supplied":deepcopy(note)});continue
        mm=value*{"mm":1,"cm":10,"m":1000}[unit]
        if axis in sizes and abs(sizes[axis]["mm"]-mm)>.01:
            raise ValueError("Different dimensions require distinct physical surfaces")
        if image:
            ref="image-literal:"+vid+":"+sha256(json.dumps([box,quote],ensure_ascii=False).encode()).hexdigest()[:20]
        sizes[axis]={"mm":mm,"basis":"source_note_dimension","refs":[ref],"source_quote":quote,
                     **({"literal_source":{"view_id":vid,"bbox_crop_1000":box,"recognition":"model_image_transcription"}} if image else {}),
                     **({"unit_basis":"source_view_dimension_consensus","unit_source_refs":[a["source_id"] for a in unit_anchors]}
                        if calibrated_unit and not explicit_unit else {}),
                     **({"normalized_dimension_anchor":deepcopy(anchor)} if bound_anchor else {}),
                     **({"printed_measurement":{"number":normalized_quote[0],"unit":normalized_quote[1]},
                         "normalization":"exact_source_unit_conversion"} if normalized_quote else {})}
    return sizes,rejected


def _bind_strict(raw,observed,ledger,anchors=None,views=None):
    if not isinstance(raw,dict) or not isinstance(raw.get("components"),list) or len(raw["components"])>MAX_COMPONENTS:
        raise ValueError("Source component contract limit exceeded")
    result,used,rejected=[],set(),[]
    for group in raw["components"]:
        if not isinstance(group,dict):
            raise ValueError("Invalid source component")
        oid,role,surfaces=(group.get(k) for k in ("object_id","role","surfaces"))
        if role not in ROLES or not isinstance(oid,str) or oid not in ledger:
            raise ValueError("Invalid source component identity")
        if not isinstance(surfaces,list) or not 1<=len(surfaces)<=MAX_SURFACES:
            raise ValueError("Source component surface limit exceeded")
        bound=[]
        group_used=set()
        for surface in surfaces:
            ids=surface.get("observation_ids") if isinstance(surface,dict) else None
            if not isinstance(ids,list) or not 1<=len(ids)<=MAX_OBSERVATIONS or any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids)):
                rejected.append({"reason":"invalid_surface_identity","supplied":deepcopy(surface)});continue
            if any(i not in observed or observed[i]["object_id"]!=oid for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            physical=surface.get("physical_source")
            context=[deepcopy(observed[i]) for i in ids]
            physical_observations=context
            owned_ids=ids
            if physical is not None:
                vid=physical.get("view_id") if isinstance(physical,dict) else None
                view=(views or {}).get(vid) if isinstance(vid,str) else None
                b=physical.get("bbox_crop_1000") if isinstance(physical,dict) else None
                if (not view or view.get("object_id")!=oid or not isinstance(b,list) or len(b)!=4
                        or any(type(n) not in (int,float) or not isfinite(n) or not 0<=n<=1000 for n in b)
                        or b[0]>=b[2] or b[1]>=b[3]):
                    raise ValueError("Physical component region has a foreign or invalid source frame")
                frame=view["bbox_normalized"];l,t,r,bottom=frame
                region=[l+(r-l)*b[0]/1000,t+(bottom-t)*b[1]/1000,l+(r-l)*b[2]/1000,t+(bottom-t)*b[3]/1000]
                physical_id="physical:"+vid+":"+sha256(json.dumps(b).encode()).hexdigest()[:20]
                physical_observations=[{"id":physical_id,"object_id":oid,"role":"physical_feature_region",
                    "source":{"view_id":vid,"page":view["page"],"bbox_normalized":region,
                              "physical_source":deepcopy(physical)}}]
                owned_ids=[physical_id]
                if physical_id in used or physical_id in group_used:
                    raise ValueError("Physical component region reused")
            elif any(i in used or (i in group_used and observed[i]["role"]=="native_footprint_candidate") for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            if any((role=="led_strip_run") != (observed[i]["role"]=="lighting") for i in ids):
                raise ValueError("Component type conflicts with physical evidence")
            sizes,issues=_note_dimensions(surface.get("dimension_notes"),oid,ids,observed,ledger,anchors or {})
            rejected.extend(issues)
            bound.append({"id":"surface-"+sha256(json.dumps(sorted(owned_ids)).encode()).hexdigest()[:20],
                          "observations":physical_observations,"dimensions":sizes,
                          **({"supporting_observations":context} if physical is not None else {})})
            group_used.update(owned_ids)
        used.update(group_used)
        if bound:
            native=[(s,o["source"]) for s in bound for o in s["observations"] if o["role"]=="native_footprint_candidate"]
            for i,(a,first) in enumerate(native):
                for b,second in native[i+1:]:
                    if a is b or first["view_id"]!=second["view_id"]:
                        continue
                    x,y=first["bbox_normalized"],second["bbox_normalized"]
                    if min(x[2],y[2])-max(x[0],y[0])>1e-6 and min(x[3],y[3])-max(x[1],y[1])>1e-6:
                        raise ValueError("Physical surfaces overlap in their native plan")
            ident="source-component-"+sha256(json.dumps(sorted(s["id"] for s in bound)).encode()).hexdigest()[:20]
            result.append({"id":ident,"object_id":oid,"role":role,"surfaces":bound})
    return {"version":VERSION,"components":result,"audit":{"limit":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
            "observations":len(observed),"represented":len(used),"unassigned_observation_ids":sorted(set(observed)-used),"rejected":rejected}}


def bind(raw,observed,ledger,anchors=None,views=None):
    """A rejected extra component cannot erase independently valid siblings.

    Validate each component strictly, then reject BOTH owners of a shared physical
    observation. The result is independent of model row order and never prices
    the same source surface twice.
    """
    if not isinstance(raw,dict) or not isinstance(raw.get("components"),list) or len(raw["components"])>MAX_COMPONENTS:
        raise ValueError("Source component contract limit exceeded")
    valid,rejected=[],[]
    for group in raw["components"]:
        try:
            result=_bind_strict({"components":[group]},observed,ledger,anchors,views)
            valid.extend(result["components"])
            rejected.extend(result["audit"]["rejected"])
        except ValueError as exc:
            rejected.append({"reason":str(exc),"supplied":deepcopy(group)})
    ids=[{o["id"] for surface in group["surfaces"] for o in surface["observations"]} for group in valid]
    conflicting={i for i,first in enumerate(ids) for j,second in enumerate(ids) if i!=j and first&second}
    # Closely overlapping primary regions cannot prove two different sheet
    # components. Stacked features should use their distinct elevation regions;
    # a shared Top view belongs in supporting context.
    for i,first in enumerate(valid):
        for j,second in enumerate(valid[i+1:],i+1):
            if first["object_id"]!=second["object_id"] or {first["role"],second["role"]}!={"worktop","fixed_open_shelf"}:continue
            for a in (o for s in first["surfaces"] for o in s["observations"] if o["role"]=="physical_feature_region"):
                for b in (o for s in second["surfaces"] for o in s["observations"] if o["role"]=="physical_feature_region"):
                    x,y=a["source"],b["source"]
                    if x["view_id"]!=y["view_id"]:continue
                    x,y=x["bbox_normalized"],y["bbox_normalized"]
                    overlap=max(0,min(x[2],y[2])-max(x[0],y[0]))*max(0,min(x[3],y[3])-max(x[1],y[1]))
                    area=min((x[2]-x[0])*(x[3]-x[1]),(y[2]-y[0])*(y[3]-y[1]))
                    if overlap/area>.8:conflicting.update((i,j))
    accepted=[]
    for i,group in enumerate(valid):
        if i in conflicting:
            rejected.append({"reason":"ambiguous_physical_component_ownership","supplied":group})
        else:accepted.append(group)
    used={o["id"] for group in accepted for surface in group["surfaces"]
          for o in surface.get("supporting_observations",surface["observations"])}
    return {"version":VERSION,"components":accepted,"audit":{"limit":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
        "observations":len(observed),"represented":len(used),"unassigned_observation_ids":sorted(set(observed)-used),
        "rejected":rejected,"status":"partial" if rejected or set(observed)-used else "bound"}}


def _same_physical_component(first, second):
    """Small crop adjustments do not create a new material owner during repair."""
    if (first["object_id"],first["role"]) != (second["object_id"],second["role"]):return False
    a=[o for surface in first["surfaces"] for o in surface["observations"]]
    b=[o for surface in second["surfaces"] for o in surface["observations"]]
    if {o["id"] for o in a}&{o["id"] for o in b}:return True
    for x in a:
        for y in b:
            if x["source"]["view_id"] != y["source"]["view_id"]:continue
            u,v=x["source"]["bbox_normalized"],y["source"]["bbox_normalized"]
            overlap=max(0,min(u[2],v[2])-max(u[0],v[0]))*max(0,min(u[3],v[3])-max(u[1],v[1]))
            area=min((u[2]-u[0])*(u[3]-u[1]),(v[2]-v[0])*(v[3]-v[1]))
            if area>0 and overlap/area>.8:return True
    return False


def resolve(invoke,input_rows,analyze,inventory,views,images,geometry,request,payload):
    ledger=source_ledger(input_rows,inventory["objects"])
    required={oid:u.get("source_requirements",[]) for oid,u in analyze.get("understanding",{}).items()}
    active={oid for oid,rows in required.items() if any(r.get("polarity")=="required" and r.get("scope")!="unresolved"
            and r["kind"] in {"material","operation","dimension"} and set(r["roles"]) & {"tabletop","shared_worktop","fixed_open_shelf","led_strip_run"} for r in rows)}
    required_roles={oid:sorted({"worktop" if role in {"tabletop","shared_worktop"} else role
        for r in rows if r.get("polarity")=="required" and r.get("scope")!="unresolved"
        for role in r.get("roles",()) if role in {"tabletop","shared_worktop","fixed_open_shelf"}})
        for oid,rows in required.items() if oid in active}
    observed={i:r for i,r in candidates(inventory,views).items() if r["object_id"] in active}
    if not observed:
        audit={"limit":MAX_COMPONENTS,"observations":0,"represented":0,"unassigned_observation_ids":[]}
        if any(required_roles.values()):
            audit.update(required_roles_by_object=required_roles,status="source_observations_unavailable")
        return {"version":VERSION,"components":[],"audit":audit}
    anchors={r["source_id"]:{**r,"object_id":oid} for oid,obj in geometry["objects"].items()
             for rows in obj["printed_dimensions"].values() for r in rows}
    system="""Bind manufacturing source notes to supplied physical component observations.
Each object_id is ONE physical commercial object with linked views. Identity is locked.
Each surface MUST locate its own physical_source {view_id,bbox_crop_1000}, a tight
0-1000 box around the physical material in the clean supplied view, not its caption.
These physical regions own the material quantity. observation_ids are supporting
source context and can be shared ONLY when distinct primary physical regions prove
distinct components. A shared plan footprint is not two separately owned surfaces.
For an upper floating shelf and lower worktop prefer their different HEIGHTS in
an elevation as primary regions; use their Top view as supporting context.
Do not identify background gypsum construction or a text block as a worktop.
Group only observations of the SAME physical worktop, visible shelf or lighting run.
A worktop may have several non-overlapping surfaces with DIFFERENT lengths/depths.
Keep those surfaces inside ONE worktop component, with separate dimension_notes.
Do not create a new component merely because its depth changes. Each observation ID
may support multiple components but MUST NOT create a repeated physical material
region. A whole-component front observation can support its multiple surfaces.
Observed horizontal-feature roles are provisional: use the image and notes to distinguish
the upper floating shelf from the lower worktop. Never reuse the same physical observation
for both. Keep the floating upper shelf separate from the lower worktop.
Native plan footprints are candidates, not material facts. A carcass footprint
may be smaller than its worktop: prefer explicit outer-panel dimensions in the
corresponding elevation notes over an underlying cabinet footprint assumption. They may support a worktop
only when explicit source notes or visible worktop observations establish that worktop.
Use a distinct native footprint for each surface of a stepped/compound worktop.
Read ALL linked views. Do not count alternative views twice or invent hidden parts.
Cabinet interior shelf-count notes do not identify the visible floating shelf.
For dimension_notes quote existing source_text with its source_ref, or copy a literal
annotation VISIBLE in a supplied image. For image transcription use source_ref
image:<view_id> and bbox_crop_1000 tightly around the TEXT, with its printed number
and unit. number/unit may retain the printed pair or be its exact unit conversion,
for example quote46cm can be number46/unitcm or number460/unitmm. The physical
value must exactly agree with the quoted measurement. Never invent OCR references.
An already normalized printed dimension may use source_ref dimension:<source_id>
from normalized_dimension_anchors, its exact label, printed number and established unit.
A bare printed number transcribed from an image may use the common unit ONLY when
at least two supplied normalized anchors in that SAME view establish that unit.
Keep the exact bare quote and its text crop; never infer units from another view.
Otherwise bare numbers without units must be left for calibrated geometric measurement.
length is the long axis, width is physical depth, thickness is stock thickness.
Do not confuse radius, depth and thickness. Use null bbox_crop_1000 for existing refs.
Different depth notes belong to separate surfaces. Never resolve them by averaging.
No prices, new objects, default dimensions, unsupported seams or invented materials.
Return JSON with at most """+str(MAX_COMPONENTS)+""" components, """+str(MAX_SURFACES)+""" surfaces per component,
"""+str(MAX_NOTES)+""" notes and """+str(MAX_OBSERVATIONS)+""" observations per surface, matching:
"""+json.dumps(schema(),ensure_ascii=False)
    base_context={"source_text":ledger,"source_requirements":required,"observations":observed,
                  "normalized_dimension_anchors":anchors,"projections":analyze["islands"]}
    raw_attempts=[]
    def call(stage,context,validator):
        content=[payload(context)]
        for vid in sorted({r["source"]["view_id"] for r in observed.values()}):content.extend(images[vid][:2])
        from agents.anthropic_adapter import strip_schema_for_claude
        response_schema=schema()
        component=response_schema["properties"]["components"]["items"]["properties"]
        component["object_id"]["enum"]=sorted(active)
        component["role"]["enum"]=[r for r in ROLES if r!="led_strip_run" or any(o["role"]=="lighting" for o in observed.values())]
        component["surfaces"]["items"]["properties"]["observation_ids"]["items"]["enum"]=sorted(observed)
        component["surfaces"]["items"]["properties"]["physical_source"]["properties"]["view_id"]["enum"]=sorted({r["source"]["view_id"] for r in observed.values()})
        params=request(system,content,max_tokens=9000)
        params["output_config"]["format"]={"type":"json_schema","schema":strip_schema_for_claude(response_schema)}
        def validate(raw):
            raw_attempts.append(deepcopy(raw))
            return validator(raw)
        return invoke(stage,params,validate)
    def issues(result):
        rows=list(result["audit"].get("rejected",()))
        present={(c["object_id"],c["role"]) for c in result["components"]}
        rows.extend({"reason":"required_physical_component_missing","object_id":oid,"role":role}
                    for oid,roles in required_roles.items() for role in roles if (oid,role) not in present)
        for c in result["components"]:
            for surface in c["surfaces"]:
                sizes=_measure_surface(surface,c["object_id"],analyze,views,geometry)
                axes=("length",) if c["role"]=="led_strip_run" else ("length","width")
                if any(not sizes.get(axis,{}).get("mm") for axis in axes):
                    rows.append({"reason":"component_dimensions_unresolved","object_id":c["object_id"],
                                 "role":c["role"],"surface_id":surface["id"]})
        return rows
    try:
        result=call("manufacturing-source-components",base_context,lambda raw:bind(raw,observed,ledger,anchors,views))
        initial_raw=raw_attempts[-1]
    except (ValueError,RuntimeError,TimeoutError,APIError) as exc:
        result={"version":VERSION,"components":[],"audit":{"limit":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
            "observations":len(observed),"represented":0,"unassigned_observation_ids":sorted(observed),
            "status":"binding_failed","error":str(exc),"rejected":[{"reason":str(exc)}]}}
        initial_raw=raw_attempts[-1] if raw_attempts else {"components":[]}
    initial_issues=issues(result)
    calls=0
    if initial_issues:
        # Protect each physical component, including several shelves with the
        # same role. Role alone is not a physical identity.
        accepted_ids={c["id"] for c in result["components"]}
        original_groups=initial_raw.get("components",()) if isinstance(initial_raw,dict) else ()
        def identity(raw_group):
            item=bind({"components":[raw_group]},observed,ledger,anchors,views)
            return item["components"][0] if len(item["components"])==1 else None
        originals=[(deepcopy(c),identity(c)) for c in original_groups]
        preserved=[c for c,bound in originals if bound and bound["id"] in accepted_ids
            and not bind({"components":[c]},observed,ledger,anchors,views)["audit"]["rejected"] and all(
            all(_measure_surface(surface,bound["object_id"],analyze,views,geometry).get(axis,{}).get("mm")
                for axis in (("length",) if bound["role"]=="led_strip_run" else ("length","width")))
            for surface in bound["surfaces"])]
        protected_ids={identity(c)["id"] for c in preserved}
        def repaired(raw):
            if not isinstance(raw,dict) or not isinstance(raw.get("components"),list) or len(raw["components"])>MAX_COMPONENTS:
                raise ValueError("Source component correction contract is invalid")
            replacement=[];replacement_bound=[]
            for c in raw["components"]:
                if not isinstance(c,dict) or c.get("object_id") not in active:
                    raise ValueError("Component correction has a foreign object")
                if c in preserved:continue
                bound=identity(c)
                if bound and any(_same_physical_component(bound,identity(p)) for p in preserved):
                    raise ValueError("Component correction changed an independently measured component")
                replacement.append(deepcopy(c))
                if bound:replacement_bound.append(bound)
            replacement.extend(c for c,bound in originals if bound and bound["id"] in accepted_ids
                and bound["id"] not in protected_ids
                and not any(_same_physical_component(bound,new) for new in replacement_bound))
            return bind({"components":[*preserved,*replacement]},observed,ledger,anchors,views)
        correction={**base_context,"previous_components":initial_raw,"validation_issues":initial_issues,
            "protected_components":preserved,"corrective_call_limit":MAX_CORRECTIVE_CALLS,
            "instruction":"Single corrective pass. Reinspect the original linked images. Resolve physical ownership before dimensions. "
                "Locate a tight physical_source region for every source-observed component. Use distinct elevation heights for stacked features. "
                "Observation IDs are supporting context, not physical surface identities; sharing one cannot duplicate its material area. "
                "Use the actual OCR paragraph containing each quote, or an image transcription with its text crop. "
                "Bare printed dimension numbers must use the supplied normalized dimension anchor and its established unit. "
                "Represent every required physical role. Keep protected components exactly unchanged or omit them; runtime retains them. "
                "Return the same component schema, no new commercial objects, invented references, dimensions or prices."}
        calls=MAX_CORRECTIVE_CALLS
        try:
            result=call("manufacturing-source-components-correction",correction,repaired)
        except (ValueError,RuntimeError,TimeoutError,APIError) as exc:
            result["audit"]["correction_error"]=str(exc)
    remaining=issues(result)
    result["audit"].update(required_roles_by_object=required_roles,initial_issues=initial_issues,
        remaining_issues=remaining,max_corrective_calls=MAX_CORRECTIVE_CALLS,corrective_calls=calls,
        correction_attempted=bool(calls),status="partial" if remaining else "bound")
    return result



def _measure_surface(surface,oid,analyze,views,geometry):
    from use_cases.estimation_cb_geometry_parts import dimension
    from use_cases.estimation_geometry_scale import corroborated_scale
    sizes=deepcopy(surface["dimensions"])
    observations=sorted(surface["observations"],key=lambda o:o["role"]!="native_footprint_candidate")
    for observation in observations:
        source=observation["source"];vid=source["view_id"];view=views[vid]
        projection=analyze["islands"][vid]
        calibration=corroborated_scale(view,geometry["objects"][oid]["printed_dimensions"])
        if not calibration or projection not in {"Front elevation","Rear view","Top view"}:continue
        scale,anchor=calibration;l,t,r,b=view["bbox_normalized"];a,c,d,e=source["bbox_normalized"]
        width=(d-a)/(r-l)*view["width"]*scale;depth=(e-c)/(b-t)*view["height"]*scale
        refs=[anchor["source_id"],surface["id"]]
        if "length" not in sizes and width>0:
            sizes["length"]={**dimension(round(width/5)*5,"scaled_projection",refs),"reason":"Calibrated observed extent, preliminary construction geometry."}
        if projection=="Top view" and "width" not in sizes and depth>0:
            sizes["width"]={**dimension(round(depth/5)*5,"scaled_projection",refs),"reason":"Calibrated native footprint depth, preliminary."}
    return sizes


def compile_components(parts,inventory,analyze,views,geometry,binding):
    from use_cases.estimation_cb_geometry_parts import part,stock,dimension
    for component in binding["components"]:
        oid,role,ident=component["object_id"],component["role"],component["id"]
        obj=parts["objects"][oid];scopes=[*obj["blocks"],*obj["shared_parts"]]
        if any(p.get("instance_ref")==ident for s in scopes for p in s["parts"]):continue
        target=None
        if role=="worktop":
            worktops=[s for s in obj["shared_parts"] if s.get("role")=="worktop"]
            represented=[p for s in worktops for p in s["parts"] if p["role"]=="shared_worktop" and (
                (p.get("worktop_outline",{}).get("area_basis")=="gross_plan_outline" and p["worktop_outline"].get("surfaces"))
                or all(v.get("mm") is not None for v in p["dimensions"].values()))]
            if represented:continue
            if len(worktops)==1:target=worktops[0]
        measured=[_measure_surface(s,oid,analyze,views,geometry) for s in component["surfaces"]]
        sources=[o["source"] for s in component["surfaces"] for o in s["observations"]]
        timber=any(r.get("polarity")=="required" and r.get("scope")!="unresolved"
                   and r["kind"]=="material" and set(r.get("concepts",())) & {"material.butcher_block","material.solid_wood"}
                   and (role=="worktop" and set(r["roles"]) & {"tabletop","shared_worktop"} or role in r["roles"])
                   for r in analyze.get("understanding",{}).get(oid,{}).get("source_requirements",()))
        thicknesses=[s["thickness"] for s in measured if "thickness" in s]
        thickness=deepcopy(thicknesses[0]) if thicknesses and len({t["mm"] for t in thicknesses})==1 else {**stock(30 if role=="worktop" or timber else 17),"policy":VERSION}
        if role=="worktop":
            resolved=all(all(d.get(k,{}).get("mm") for k in ("length","width")) for d in measured)
            length=dimension(sum(d["length"]["mm"] for d in measured) if resolved else None,"construction_assumption",[ident])
            width=dimension(max(d["width"]["mm"] for d in measured) if resolved else None,"construction_assumption",[ident])
            row=part("shared_worktop",material="source-specified worktop stock",length=length,width=width,thickness=thickness)
            if resolved:
                surfaces=[]
                for s,d in zip(component["surfaces"],measured):
                    l,w=d["length"]["mm"],d["width"]["mm"]
                    surfaces.append({"id":s["id"],"material_role":"main_worktop","area_m2":round(l*w/1_000_000,6),
                        "polygon_mm":[[0,0],[l,0],[l,w],[0,w]],"coordinate_frame":"surface_local_mm",
                        "dimensions":d,"observations":deepcopy(s["observations"])})
                row["worktop_outline"]={"area_basis":"gross_plan_outline","geometry_basis":VERSION,
                    "source_refs":[ident],"surfaces":surfaces,"kitchen_worktop":False}
        else:
            if len(measured)!=1:continue  # A visible shelf/light needs its own physical owner.
            sizes=measured[0]
            if role=="led_strip_run":sizes={k:v for k,v in sizes.items() if k=="length"}
            else:
                for k in ("length","width"):sizes.setdefault(k,dimension(None,"unresolved",[ident]))
                sizes["thickness"]=thickness
            row=part(role,material="LED strip standard output" if role=="led_strip_run" else "visible shelf panel stock",**sizes)
        row.update(instance_ref=ident,inventory_item_id=target["id"] if target else ident,count_refs=[ident],
                   quantity_basis="one distinct source-observed component",source_component_binding=deepcopy(component),construction_policy=VERSION)
        if target is not None:
            scope_id=target["id"]
            removed=[p for p in target["parts"] if p["role"]=="shared_worktop"]
            target["superseded_source_placeholders"]=deepcopy(removed)
            target["parts"]=[p for p in target["parts"] if p not in removed]+[row]
        else:
            scope_id=ident
            scope={"id":ident,"role":"lighting" if role=="led_strip_run" else role,"parts":[row],
                   "review":["Source-observed component, with separately bound surface geometry."]}
            obj["shared_parts"].append(scope)
            inventory["objects"][oid]["items"].append({"id":ident,"kind":"element","role":scope["role"],
                "quantity":1,"source_refs":deepcopy(sources),"children":[]})
        context_sources=[o["source"] for surface in component["surfaces"] for o in surface.get("supporting_observations",())]
        for finding in inventory["objects"][oid]["source_review_findings"]:
            if finding["source"] in sources or finding["source"] in context_sources:
                owners=list(dict.fromkeys([*(finding.get("candidate_owner_ids") or ()),scope_id]))
                finding.update(status="assigned",candidate_owner_ids=owners,disposition=VERSION,
                               evidence_role="supporting_context" if finding["source"] in context_sources else "physical_owner")
    # A recognized shelf remains a physical unresolved component even if its
    # ownership cannot be proved after the bounded correction. Never erase it
    # from Parts merely because the cabinet recipe itself is priceable.
    for oid,roles in binding["audit"].get("required_roles_by_object",{}).items():
        if "fixed_open_shelf" not in roles:continue
        obj=parts["objects"][oid]
        if any(p["role"]=="fixed_open_shelf" for scope in [*obj["blocks"],*obj["shared_parts"]] for p in scope["parts"]):continue
        ident="source-component-pending-"+sha256((oid+":fixed_open_shelf").encode()).hexdigest()[:20]
        unknown=dimension(None,"unresolved",[ident])
        row=part("fixed_open_shelf",material="visible shelf panel stock",length=deepcopy(unknown),width=deepcopy(unknown),thickness=deepcopy(unknown))
        row.update(quantity=None,quantity_pending=True,instance_ref=ident,inventory_item_id=ident,
                   quantity_basis="recognized source feature; physical ownership unresolved",construction_policy=VERSION)
        obj["shared_parts"].append({"id":ident,"role":"fixed_open_shelf","parts":[row],
            "review":["Recognized wall shelf requires physical ownership and dimensions."]})
        inventory["objects"][oid]["items"].append({"id":ident,"kind":"element","role":"fixed_open_shelf",
            "quantity":None,"source_refs":[],"children":[]})
    for obj in parts["objects"].values():obj["source_component_audit"]=deepcopy(binding["audit"])
