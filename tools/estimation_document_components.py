"""Source-bound component geometry, one physical component with several surfaces.

An additive Estimation stage, never a Detection regrouping or a free-form BOM.
Source observations, native footprints, dimensions and material requirements
remain distinct. Existing independently measured recipes keep priority.
"""
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
import re

from use_cases.estimation_requirements import source_ledger, MAX_QUOTE
from use_cases.manufacturing_lexicon import normalize_hebrew

VERSION = "source_component_binding_v2"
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
    surface={"observation_ids":{"type":"array","minItems":1,"maxItems":MAX_OBSERVATIONS,"items":{"type":"string"}},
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
        units={"mm":r"(?<!\w)(?:mm|ממ)(?!\w)","cm":r"(?<!\w)(?:cm|סמ)(?!\w)","m":r"(?<!\w)(?:metres?|meters?|מטר|מטרים)(?!\w)"}
        numbers=[float(n.replace(',','.')) for n in re.findall(r"\d+(?:[.,]\d+)?",quote)]
        if not bound_anchor and (value not in numbers or not re.search(units[unit],text)):
            rejected.append({"reason":"printed_number_or_explicit_unit_missing","supplied":deepcopy(note)});continue
        if image and axis=="thickness" and not re.search(r"עובי|thick|толщ",quote,re.I):
            rejected.append({"reason":"thickness_label_missing","supplied":deepcopy(note)});continue
        mm=value*{"mm":1,"cm":10,"m":1000}[unit]
        if axis in sizes and abs(sizes[axis]["mm"]-mm)>.01:
            raise ValueError("Different dimensions require distinct physical surfaces")
        if image:
            ref="image-literal:"+vid+":"+sha256(json.dumps([box,quote],ensure_ascii=False).encode()).hexdigest()[:20]
        sizes[axis]={"mm":mm,"basis":"source_note_dimension","refs":[ref],"source_quote":quote,
                     **({"literal_source":{"view_id":vid,"bbox_crop_1000":box,"recognition":"model_image_transcription"}} if image else {}),
                     **({"normalized_dimension_anchor":deepcopy(anchor)} if bound_anchor else {})}
    return sizes,rejected


def _bind_strict(raw,observed,ledger,anchors=None):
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
            if any(i not in observed or observed[i]["object_id"]!=oid or i in used
                   or (i in group_used and observed[i]["role"]=="native_footprint_candidate") for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            if any((role=="led_strip_run") != (observed[i]["role"]=="lighting") for i in ids):
                raise ValueError("Component type conflicts with physical evidence")
            sizes,issues=_note_dimensions(surface.get("dimension_notes"),oid,ids,observed,ledger,anchors or {})
            rejected.extend(issues)
            bound.append({"id":"surface-"+sha256(json.dumps(sorted(ids)).encode()).hexdigest()[:20],
                          "observations":[deepcopy(observed[i]) for i in ids],"dimensions":sizes})
            group_used.update(ids)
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


def bind(raw,observed,ledger,anchors=None):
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
            result=_bind_strict({"components":[group]},observed,ledger,anchors)
            valid.extend(result["components"])
            rejected.extend(result["audit"]["rejected"])
        except ValueError as exc:
            rejected.append({"reason":str(exc),"supplied":deepcopy(group)})
    ids=[{o["id"] for surface in group["surfaces"] for o in surface["observations"]} for group in valid]
    conflicting={i for i,first in enumerate(ids) for j,second in enumerate(ids) if i!=j and first&second}
    accepted=[]
    for i,group in enumerate(valid):
        if i in conflicting:
            rejected.append({"reason":"ambiguous_physical_component_ownership","supplied":group})
        else:accepted.append(group)
    used={o["id"] for group in accepted for surface in group["surfaces"] for o in surface["observations"]}
    return {"version":VERSION,"components":accepted,"audit":{"limit":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
        "observations":len(observed),"represented":len(used),"unassigned_observation_ids":sorted(set(observed)-used),
        "rejected":rejected,"status":"partial" if rejected or set(observed)-used else "bound"}}


def resolve(invoke,input_rows,analyze,inventory,views,images,geometry,request,payload):
    ledger=source_ledger(input_rows,inventory["objects"])
    required={oid:u.get("source_requirements",[]) for oid,u in analyze.get("understanding",{}).items()}
    active={oid for oid,rows in required.items() if any(r.get("polarity")=="required" and r.get("scope")!="unresolved"
            and r["kind"] in {"material","operation","dimension"} and set(r["roles"]) & {"tabletop","shared_worktop","fixed_open_shelf","led_strip_run"} for r in rows)}
    observed={i:r for i,r in candidates(inventory,views).items() if r["object_id"] in active}
    if not observed:
        return {"version":VERSION,"components":[],"audit":{"limit":MAX_COMPONENTS,"observations":0,"represented":0,"unassigned_observation_ids":[]}}
    anchors={r["source_id"]:{**r,"object_id":oid} for oid,obj in geometry["objects"].items()
             for rows in obj["printed_dimensions"].values() for r in rows}
    system="""Bind manufacturing source notes to supplied physical component observations.
Each object_id is ONE physical commercial object with linked views. Identity is locked.
Group only observations of the SAME physical worktop, visible shelf or lighting run.
A worktop may have several non-overlapping surfaces with DIFFERENT lengths/depths.
Keep those surfaces inside ONE worktop component, with separate dimension_notes.
Do not create a new component merely because its depth changes. Each observation ID
must belong to only one component. A whole-component front observation can be
shared by its surfaces, while each native footprint is allocated to only ONE surface.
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
and unit. Do not invent OCR references or attach a value absent from the quoted text.
An already normalized printed dimension may use source_ref dimension:<source_id>
from normalized_dimension_anchors, its exact label, printed number and established unit.
Otherwise bare numbers without units must be left for calibrated geometric measurement.
length is the long axis, width is physical depth, thickness is stock thickness.
Do not confuse radius, depth and thickness. Use null bbox_crop_1000 for existing refs.
Different depth notes belong to separate surfaces. Never resolve them by averaging.
No prices, new objects, default dimensions, unsupported seams or invented materials.
Return JSON with at most """+str(MAX_COMPONENTS)+""" components, """+str(MAX_SURFACES)+""" surfaces per component,
"""+str(MAX_NOTES)+""" notes and """+str(MAX_OBSERVATIONS)+""" observations per surface, matching:
"""+json.dumps(schema(),ensure_ascii=False)
    content=[payload({"source_text":ledger,"source_requirements":required,"observations":observed,
                      "normalized_dimension_anchors":anchors,"projections":analyze["islands"]})]
    for vid in sorted({r["source"]["view_id"] for r in observed.values()}):content.extend(images[vid][:2])
    try:
        from agents.anthropic_adapter import strip_schema_for_claude
        response_schema=schema()
        component=response_schema["properties"]["components"]["items"]["properties"]
        component["object_id"]["enum"]=sorted(active)
        component["role"]["enum"]=[r for r in ROLES if r!="led_strip_run" or any(o["role"]=="lighting" for o in observed.values())]
        surface=component["surfaces"]["items"]["properties"]
        surface["observation_ids"]["items"]["enum"]=sorted(observed)
        params=request(system,content,max_tokens=9000)
        params["output_config"]["format"]={"type":"json_schema","schema":strip_schema_for_claude(response_schema)}
        return invoke("manufacturing-source-components",params,lambda raw:bind(raw,observed,ledger,anchors))
    except (ValueError,RuntimeError) as exc:
        return {"version":VERSION,"components":[],"audit":{"limit":MAX_COMPONENTS,"observations":len(observed),
                "represented":0,"unassigned_observation_ids":sorted(observed),"status":"binding_failed","error":str(exc)}}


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
                   and (role=="worktop" and "tabletop" in r["roles"] or role in r["roles"])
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
        for finding in inventory["objects"][oid]["source_review_findings"]:
            if finding["source"] in sources:finding.update(status="assigned",candidate_owner_ids=[scope_id],disposition=VERSION)
    for obj in parts["objects"].values():obj["source_component_audit"]=deepcopy(binding["audit"])
