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
from tools.estimation_worktop_geometry import (MAX_SOURCE_CONTOURS, MAX_SOURCE_POLYGON_POINTS,
    bind_source_contour, dimensioned_source_outline, source_edge_choices, dimension_rectangles,
    corresponding_plan_contour, source_contour_dimensions)

VERSION = "source_component_binding_v6"
MAX_CORRECTIVE_CALLS = 1
MAX_COMPONENTS = 64
MAX_SURFACES = 16
MAX_SHELF_SURFACES = 1
MAX_NOTES = 6
MAX_OBSERVATIONS = 8
DIMENSION_AXES = ("length", "width", "thickness")
REPAIR_VERSION = "source_component_repair_v1"
ROLES = ("worktop", "fixed_open_shelf", "led_strip_run")
SOURCE_ROLES = {"worktop", "fixed_open_shelf", "lighting"}
ORTHOGRAPHIC_CORRESPONDENCE_INSTRUCTIONS = """
For each LOCKED named carrier, FIRST fill view_correspondences, before components
or repairs. Write one short source_placement sentence locating the part relative to the assembly
turn, mirrors, open/glazed tiers and drawers. Do this before measurements.
Identify the elevation showing that SAME front composition and record the
actual thin material-edge native IDs as elevation_candidate_ids. A perpendicular
return's Side view is its metric frontage. Then choose plan_source consistent
with that calibrated edge span, rotating axes as required. A matching depth
alone cannot identify a wing. The code cross-checks the two metric spans.
Never use the whole cabinet or its side as the material edge. If the mapping
cannot be proved, omit that correspondence and leave metric geometry unknown.
source_placement is audit context, not a second description of the whole object;
keep it to one sentence and at most """+str(MAX_QUOTE)+""" characters.
"""


def dimension_detail_bands(view):
    """Readable dimension strips around native thin horizontal material bands.

    These are additional views of existing pixels, never dimension facts or a
    pen-weight filter. Merge close strips and retain the complete clean image.
    """
    if view.get('projection') not in {'Front elevation','Rear view','Side view'}:
        return []
    width,height=view.get('width',0),view.get('height',0)
    if not width or not height:
        return []
    intervals=[]
    margin=max(24,height*.04)
    for contour in view.get('candidates',()):
        l,t,r,b=contour['bbox']
        if r-l >= 8*max(b-t,1) and 0 < b-t <= height*.04:
            intervals.append([max(0,int(t-margin)),min(height,int(b+margin+1))])
    merged=[]
    for top,bottom in sorted(intervals):
        if merged and top<=merged[-1][1]:
            merged[-1][1]=max(merged[-1][1],bottom)
        else:
            merged.append([top,bottom])
    return [[0,top,width,bottom] for top,bottom in merged]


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
            result[key] = {"id":key, "object_id":oid, "role":finding["role"], "source":source,
                           'evidence_kind':finding.get('kind'),
                           'named_carrier':finding.get('kind')=='front' and bool(source.get('source_text'))}
        # Native plan footprints are candidates, not yet material/part facts.
        # Explicit worktop/shelf source requirements must support their use.
        for vid, view in views.items():
            if view["object_id"] != oid:
                continue
            from use_cases.estimation_v9_inventory import page_box
            projection=next((v["type"] for sheet in inventory["sheets"] for v in sheet["views"] if v["id"]==vid),None)
            if projection!="Top view":
                continue
            for contour in [*view.get("candidates", ()), *view.get('source_contours', ())]:
                key="native:"+vid+":"+contour["id"]
                result[key]={"id":key,"object_id":oid,"role":"native_footprint_candidate",
                    "source":{"view_id":vid,"page":view["page"],"candidate_id":contour["id"],
                              "bbox_normalized":page_box(contour["bbox"],view,size=(view["width"],view["height"]))}}
        if not any(row["object_id"] == oid for row in result.values()):
            continue  # A whole view alone is not a discovered component.
        # All owned linked views are evidence context, never extra quantities.
        # A Top-only discovery must not hide the shelf/worktop elevation.
        for vid, view in views.items():
            if view["object_id"] != oid or "page" not in view or "bbox_normalized" not in view:
                continue
            key = "linked-view:" + vid
            result[key] = {"id": key, "object_id": oid, "role": "linked_view_context",
                           "source": {"view_id": vid, "page": view["page"],
                                      "bbox_normalized": view["bbox_normalized"]}}
    return result


def schema():
    note={"axis":{"type":"string","enum":["length","width","thickness"]},
          "source_ref":{"type":"string"},"quote":{"type":"string","maxLength":MAX_QUOTE},
          "bbox_crop_1000":{"anyOf":[{"type":"array","items":{"type":"number","minimum":0,"maximum":1000},"minItems":4,"maxItems":4},{"type":"null"}]},
          "number":{"type":"number","exclusiveMinimum":0},"unit":{"type":"string","enum":["mm","cm","m"]}}
    ids={"type":"array","maxItems":MAX_SOURCE_CONTOURS,"items":{"type":"string"}}
    box={"type":"array","minItems":4,"maxItems":4,"items":{"type":"number","minimum":0,"maximum":1000}}
    physical={"view_id":{"type":"string"},"candidate_ids":deepcopy(ids),
              "bbox_crop_1000":{"anyOf":[box,{"type":"null"}]},
              'leader_id':{'anyOf':[{'type':'string'},{'type':'null'}]},
              'tip_index':{'anyOf':[{'type':'integer','minimum':0},{'type':'null'}]}}
    native_plan={'view_id':{'type':'string'},'candidate_ids':{**deepcopy(ids),'minItems':1}}
    elevation_fields={'source_placement':{'type':'string','minLength':1,'maxLength':MAX_QUOTE},**deepcopy(native_plan)}
    traced_plan={"view_id":{"type":"string"},
          "polygon_crop_1000":{"type":"array","minItems":3,"maxItems":MAX_SOURCE_POLYGON_POINTS,
              "items":{"type":"array","minItems":2,"maxItems":2,"items":{"type":"number","minimum":0,"maximum":1000}}}}
    surface={"observation_ids":{"type":"array","minItems":1,"maxItems":MAX_OBSERVATIONS,"items":{"type":"string"}},
             "physical_source":{"type":"object","properties":physical,"required":list(physical),"additionalProperties":False},
             "elevation_source":{"anyOf":[{'type':'object','properties':elevation_fields,'required':list(elevation_fields),'additionalProperties':False},{'type':'null'}]},
             "plan_source":{"anyOf":[{'type':'object','properties':native_plan,'required':list(native_plan),'additionalProperties':False},
                  {"type":"object","properties":traced_plan,"required":list(traced_plan),"additionalProperties":False},{"type":"null"}]},
             "dimension_notes":{"type":"array","maxItems":MAX_NOTES,"items":{"type":"object","properties":note,"required":list(note),"additionalProperties":False}}}
    def component(roles, limit):
        fields = {"object_id": {"type": "string"}, "role": {"type": "string", "enum": roles},
                  "surfaces": {"type": "array", "minItems": 1, "maxItems": limit,
                               "items": {"type": "object", "properties": deepcopy(surface),
                                         "required": list(surface), "additionalProperties": False}}}
        return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    return {"type":"object","properties":{"components":{"type":"array","maxItems":MAX_COMPONENTS,
           "items":{"anyOf": [component(["worktop"], MAX_SURFACES),
                                component(["fixed_open_shelf", "led_strip_run"], MAX_SHELF_SURFACES)]}}},
           "required":["components"],"additionalProperties":False}


def correction_schema(targets):
    """One bounded repair packet, never a replacement of the whole inventory."""
    # Target-dependent ownership stays strict in repaired(). Do not multiply
    # the same nested grammar for each target and each nullable dimension.
    component = schema()["properties"]["components"]
    allowed_roles = {target['role'] for target in targets.values()}
    component['items']['anyOf'] = [branch for branch in component['items']['anyOf']
                                 if allowed_roles & set(branch['properties']['role']['enum'])]
    for branch in component['items']['anyOf']:
        branch['properties']['role']['enum'] = sorted(allowed_roles & set(branch['properties']['role']['enum']))
    repair = {"target_id": {"type": "string", "enum": sorted(targets)}, "components": component}
    return {"type": "object", "properties": {"repairs": {
        "type": "array", "maxItems": len(targets), "items": {
            'type': 'object', 'properties': repair, 'required': list(repair), 'additionalProperties': False}}},
        "required": ["repairs"], "additionalProperties": False}


def normalize_component_notes(raw):
    """Adapt a single note per axis to the existing persisted component contract."""
    result = deepcopy(raw)
    if not isinstance(result, dict):
        raise ValueError('Source component response must be an object')
    groups = result.get('components', ())
    if isinstance(result.get('repairs'), list):
        groups = [component for repair in result['repairs'] if isinstance(repair, dict)
                  for component in repair.get('components', ())]
    for group in groups:
        if not isinstance(group, dict):
            continue
        for surface in group.get('surfaces', ()):
            if not isinstance(surface, dict):
                continue
            notes = surface.get('dimension_notes')
            if not isinstance(notes, dict):
                continue  # Historical responses still use the validated note list.
            if set(notes) != set(DIMENSION_AXES):
                raise ValueError('Dimension axes do not match the source component wire contract')
            normalized = []
            for axis in DIMENSION_AXES:
                note = notes[axis]
                if note is None:
                    continue
                if not isinstance(note, dict) or note.get('axis', axis) != axis:
                    raise ValueError('Dimension note changed its declared axis')
                normalized.append({**note, 'axis': axis})
            surface['dimension_notes'] = normalized
    correspondences=result.get('view_correspondences',[])
    if not isinstance(correspondences,list) or len(correspondences)>MAX_COMPONENTS:
        raise ValueError('View correspondence limit exceeded')
    if any(not isinstance(row,dict) for row in correspondences):
        raise ValueError('View correspondence must be a source-bound object')
    for group in groups:
        for surface in group.get('surfaces',()):
            matches=[row for row in correspondences if row.get('observation_id') in surface.get('observation_ids',())]
            if len(matches)>1:
                raise ValueError('A surface has ambiguous metric view correspondence')
            if matches:
                row=matches[0]
                surface['elevation_source']={'source_placement':row.get('source_placement'),
                    'view_id':row.get('elevation_view_id'),'candidate_ids':row.get('elevation_candidate_ids'),
                    'source_observation_id':row['observation_id']}
    return result


def _preserve_proven_dimensions(previous, replacement):
    """A missing/recopied note cannot erase an independent source measurement."""
    result = deepcopy(replacement)
    for old in previous["surfaces"]:
        if not old["dimensions"]:
            continue
        matches = [new for new in result["surfaces"] if _same_physical_component(
            {**previous, "surfaces": [old]}, {**replacement, "surfaces": [new]})]
        if len(matches) != 1:
            raise ValueError("Repair lost or ambiguously reassigned a known physical surface")
        new = matches[0]
        if old.get('plan_source') and not new.get('plan_source'):
            new['plan_source'] = deepcopy(old['plan_source'])
        for axis, value in old["dimensions"].items():
            current = new["dimensions"].get(axis)
            if current and abs(current["mm"] - value["mm"]) > .01:
                raise ValueError("Repair contradicts an independently proved dimension")
            new["dimensions"][axis] = deepcopy(value)
    return result


def _note_dimensions(notes, oid, ids, observed, ledger, anchors, *, native_edge=None, views=None):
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
        discarded_normalization=None
        if (not bound_anchor and not proofs and image and bare_number and not printed_units
                and len(set(source_pairs))==1):
            # Same-view unit witnesses, not the model's arithmetic, own this
            # exact conversion. For an unambiguous bare source numeral keep
            # the literal and audit a mistaken normalized model value.
            printed,printed_unit=source_pairs[0]
            discarded_normalization={'number':value,'unit':unit}
            physical_mm=printed*factors[printed_unit]
            value=physical_mm/factors[unit];proofs=[source_pairs[0]]
        if not bound_anchor and not proofs:
            rejected.append({"reason":"printed_number_or_explicit_unit_missing","supplied":deepcopy(note)});continue
        explicit_unit=bool(printed_units)
        calibrated_unit=bool(image and not printed_units and proofs)
        normalized_quote=(proofs[0] if proofs and proofs[0]!=(value,unit) else None)
        edge_proof = None
        if image and axis=="thickness" and not re.search(r"עובי|thick|толщ",quote,re.I):
            if native_edge and native_edge['view_id'] == vid and (views or {}).get(vid, {}).get('projection') in {
                    'Front elevation','Rear view','Side view'}:
                from use_cases.estimation_geometry_scale import corroborated_scale
                view = views[vid]
                calibration = corroborated_scale(view, {vid: [a for a in anchors.values() if a.get('view_id') == vid]})
                if calibration and bare_number:
                    left, top, right, bottom = native_edge['bbox_px']
                    measured = (bottom-top)*calibration[0]
                    if right-left <= bottom-top or abs(measured-physical_mm) > max(2*calibration[0], .08*physical_mm):
                        raise ValueError(f'Graphical thickness conflicts with native slab edge: printed {physical_mm}mm, edge {measured:.2f}mm')
                    edge_proof = {'view_id':vid,'candidate_ids':native_edge['candidate_ids'],
                                  'scale_ref':calibration[1]['source_id'],'edge_thickness_mm':round(measured,3)}
            if not edge_proof:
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
                     **({'native_edge_thickness_proof':edge_proof} if edge_proof else {}),
                     **({'discarded_model_normalization':discarded_normalization} if discarded_normalization else {}),
                     **({"printed_measurement":{"number":normalized_quote[0],"unit":normalized_quote[1]},
                         "normalization":"exact_source_unit_conversion"} if normalized_quote else {})}
    return sizes,rejected


def _validate_dimension_carrier(sizes, plan, edge, views, anchors):
    """A real number is not a valid span of every neighboring source contour."""
    from use_cases.estimation_geometry_scale import corroborated_scale
    for contour in (plan, edge):
        if not contour:
            continue
        view=views[contour['view_id']]
        calibration=corroborated_scale(view,{view['view_id']:[a for a in anchors.values() if a.get('view_id')==view['view_id']]})
        if not calibration:
            continue
        left,top,right,bottom=contour['bbox_px']
        spans = ({'length':max(right-left,bottom-top),'width':min(right-left,bottom-top)}
                 if view.get('projection')=='Top view' else {'length':right-left,'thickness':bottom-top}
                 if view.get('projection') in {'Front elevation','Rear view','Side view'} else {})
        for axis,span in spans.items():
            if axis not in sizes:
                continue
            measured=span*calibration[0]
            if abs(sizes[axis]['mm']-measured)>max(3*calibration[0],.08*measured):
                raise ValueError(f'Source dimension conflicts with selected {view.get("projection")} contour for {axis}: '
                                 f'printed {sizes[axis]["mm"]}mm, contour {measured:.2f}mm')
    for axis, value in sizes.items():
        anchor = value.get('normalized_dimension_anchor')
        if not anchor:
            continue
        for contour in (plan, edge):
            if not contour or contour['view_id'] != anchor['view_id']:
                continue
            view = views[contour['view_id']]
            projection = view.get('projection')
            bounds = contour['bbox_px']
            if projection == 'Top view' and axis in {'length', 'width'}:
                long_axis = 0 if bounds[2]-bounds[0] >= bounds[3]-bounds[1] else 1
                direction = long_axis if axis == 'length' else 1-long_axis
            elif projection in {'Front elevation', 'Rear view', 'Side view'} and axis in {'length', 'thickness'}:
                direction = 0 if axis == 'length' else 1
            else:
                continue
            if anchor['axis'] != 'xy'[direction]:
                raise ValueError(f'Dimension carrier axis mismatch for {axis}: {anchor["source_id"]}')
            size = view['width' if direction == 0 else 'height']
            ends = [n*size/1000 for n in anchor['bounds']]
            physical = [bounds[direction], bounds[direction+2]]
            tolerance = max(3., .08*(physical[1]-physical[0]))
            if any(abs(a-b) > tolerance for a,b in zip(ends, physical)):
                raise ValueError(f'Dimension carrier extent mismatch for {axis}: {anchor["source_id"]}; '
                                 f'printed span px={ends}, physical span px={physical}')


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
        limit = MAX_SURFACES if role == "worktop" else MAX_SHELF_SURFACES
        if not isinstance(surfaces,list) or not 1<=len(surfaces)<=limit:
            raise ValueError("Source component surface limit exceeded for " + role)
        bound=[]
        group_used=set()
        for surface in surfaces:
            ids=surface.get("observation_ids") if isinstance(surface,dict) else None
            if not isinstance(ids,list) or not 1<=len(ids)<=MAX_OBSERVATIONS or any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids)):
                rejected.append({"reason":"invalid_surface_identity","supplied":deepcopy(surface)});continue
            if any(i not in observed or observed[i]["object_id"]!=oid for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            physical=surface.get("physical_source")
            native,leader_proof=None,None
            plan = (bind_source_contour(surface['plan_source'], views or {}, oid, plan=True)
                    if surface.get('plan_source') is not None else None)
            elevation=(bind_source_contour(surface['elevation_source'],views or {},oid)
                       if surface.get('elevation_source') is not None else None)
            correspondence=None
            if elevation:
                source_ident=surface['elevation_source'].get('source_observation_id')
                if source_ident is not None and (source_ident not in ids or not observed[source_ident].get('named_carrier')
                                                or observed[source_ident]['role']!=role):
                    raise ValueError('Metric view correspondence has no locked source carrier')
                placement=surface['elevation_source'].get('source_placement')
                if not isinstance(placement,str) or not 0<len(placement)<=MAX_QUOTE:
                    raise ValueError('Metric elevation needs bounded source-placement evidence')
                preliminary,_=_note_dimensions([n for n in surface.get('dimension_notes',()) if n.get('axis')!='thickness'],
                    oid,ids,observed,ledger,anchors or {})
                plan,correspondence=corresponding_plan_contour(elevation,views or {},anchors or {},oid,plan,preliminary)
                if correspondence:correspondence['source_placement']=placement
            if physical is None and any(observed[i]["role"] == "linked_view_context" for i in ids):
                raise ValueError("A linked view is supporting context, not a physical part")
            context=[deepcopy(observed[i]) for i in ids]
            # The first caption reader already identified its native leader.
            # Preserve that identity; downstream geometry must not guess it
            # again or redirect a named shelf to a different label/wing.
            caption_links={(o['source']['view_id'],o['source']['annotation_id']):o['source']
                for o in context if o['role']==role and o.get('named_carrier')
                and o['source'].get('annotation_id') and o['source'].get('tips')}
            if len(caption_links)==1:
                (caption_view,caption_id),caption_source=next(iter(caption_links.items()))
                selected_tip=(physical or {}).get('tip_index')
                if len(caption_source['tips'])==1:
                    selected_tip=0
                physical={'view_id':caption_view,'leader_id':caption_view+':'+caption_id,
                          'tip_index':selected_tip,'candidate_ids':[],'bbox_crop_1000':None}
            physical_observations=context
            owned_ids=ids
            if physical is not None:
                vid=physical.get("view_id") if isinstance(physical,dict) else None
                view=(views or {}).get(vid) if isinstance(vid,str) else None
                leader_proof=None
                if isinstance(physical,dict) and physical.get('leader_id'):
                    ref=physical['leader_id']
                    if not isinstance(ref,str) or not ref.startswith(str(vid)+':A') or not ref.split(':A')[-1].isdigit():
                        raise ValueError('Native caption leader has a foreign identity')
                    index=int(ref.split(':A')[-1])-1
                    leaders=(view or {}).get('arrows',())
                    if not 0<=index<len(leaders):
                        raise ValueError('Native caption leader is unknown')
                    leader=leaders[index];tip_index=physical.get('tip_index')
                    if tip_index is None and len(leader['tips'])==1:
                        tip_index=0
                    if type(tip_index) is not int or not 0<=tip_index<len(leader['tips']):
                        raise ValueError('Native caption leader tip is ambiguous or out of range')
                    tip=leader['tips'][tip_index]
                    if len(tip.get('hits',()))!=1:
                        raise ValueError('Native caption leader does not have one proven target')
                    leader_proof={'leader_id':ref,'tip_index':tip_index,'root_px':leader['root'],
                                  'tip_px':tip['xy'],'binding_basis':tip.get('binding_basis'),'candidate_ids':tip['hits']}
                    physical={**physical,'candidate_ids':tip['hits'],'bbox_crop_1000':None}
                caption_views={row['source']['view_id'] for row in context
                               if row['role']==role and row.get('named_carrier')}
                if caption_views and vid not in caption_views:
                    raise ValueError('Physical carrier moved away from its named caption view: '+','.join(sorted(caption_views)))
                b=physical.get("bbox_crop_1000") if isinstance(physical,dict) else None
                native = (bind_source_contour(physical, views or {}, oid)
                          if isinstance(physical, dict) and physical.get('candidate_ids') else None)
                if native:
                    b = [n * 1000 / view['width' if i % 2 == 0 else 'height']
                         for i, n in enumerate(native['bbox_px'])]
                if (not view or view.get("object_id")!=oid or not isinstance(b,list) or len(b)!=4
                        or any(type(n) not in (int,float) or not isfinite(n) or not 0<=n<=1000 for n in b)
                        or b[0]>=b[2] or b[1]>=b[3]):
                    raise ValueError("Physical component region has a foreign or invalid source frame")
                frame=view["bbox_normalized"];l,t,r,bottom=frame
                region=[l+(r-l)*b[0]/1000,t+(bottom-t)*b[1]/1000,l+(r-l)*b[2]/1000,t+(bottom-t)*b[3]/1000]
                physical_id="physical:"+vid+":"+sha256(json.dumps(b).encode()).hexdigest()[:20]
                physical_observations=[{"id":physical_id,"object_id":oid,"role":"physical_feature_region",
                    "source":{"view_id":vid,"page":view["page"],"bbox_normalized":region,
                              "projection":view.get("projection"), "physical_source":{**deepcopy(physical), 'bbox_crop_1000': b},
                              **({'source_contour': native} if native else {})}}]
                if leader_proof:
                    physical_observations[0]['source']['native_caption_link']=leader_proof
                owned_ids=[physical_id]
                if physical_id in used or physical_id in group_used:
                    raise ValueError("Physical component region reused")
            elif any(i in used or (i in group_used and observed[i]["role"]=="native_footprint_candidate") for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            if any((role=="led_strip_run") != (observed[i]["role"]=="lighting") for i in ids):
                raise ValueError("Component type conflicts with physical evidence")
            sizes,issues=_note_dimensions(surface.get("dimension_notes"),oid,ids,observed,ledger,anchors or {},
                                         native_edge=elevation or (native if physical is not None else None),views=views)
            unowned={}
            for axis,value in list(sizes.items()):
                anchor=value.get('normalized_dimension_anchor')
                # A numeric anchor on another elevation can be a plinth
                # height, bay width, etc. It is not automatically stock.
                stock_edge=elevation or native
                foreign_stock=(axis=='thickness' and anchor and (not stock_edge or anchor['view_id']!=stock_edge['view_id']
                    or (views or {}).get(stock_edge['view_id'],{}).get('projection') not in {'Front elevation','Rear view','Side view'}))
                # The caption identifies the part in perspective, but a bare
                # dimension in a different view still needs plan ownership.
                perspective_literal=(leader_proof and not plan and axis in {'length','width'}
                    and (views or {}).get(vid,{}).get('projection') not in {'Top view','Front elevation','Rear view','Side view'}
                    and re.fullmatch(r'\s*\d+(?:[.,]\d+)?\s*',value.get('source_quote','')))
                foreign_span=False
                if correspondence and anchor and axis in {'length','width'} and plan:
                    try:
                        _validate_dimension_carrier({axis:value},plan,elevation,views or {},anchors or {})
                    except ValueError:
                        foreign_span=True
                if foreign_stock or perspective_literal or foreign_span:
                    unowned[axis]=sizes.pop(axis)
                    supplied=next((n for n in surface.get('dimension_notes',()) if n.get('axis')==axis),None)
                    issues.append({'reason':'dimension_carrier_unresolved','axis':axis,'supplied':deepcopy(supplied)})
            _validate_dimension_carrier(sizes, plan, elevation or (native if physical is not None else None), views or {}, anchors or {})
            rejected.extend(issues)
            bound.append({"id":"surface-"+sha256(json.dumps(sorted(owned_ids)).encode()).hexdigest()[:20],
                          "observations":physical_observations,"dimensions":sizes,
                          **({'plan_source': plan} if plan else {}),
                          **({'elevation_source':elevation} if elevation else {}),
                          **({'view_correspondence':correspondence} if correspondence else {}),
                          **({'unbound_dimension_readings':unowned} if unowned else {}),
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


def bind(raw,observed,ledger,anchors=None,views=None, *, parts=None):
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
            if first["object_id"] == second["object_id"] and _same_elevation_shelf_observation(first, second):
                conflicting.update((i,j))
            if first["object_id"] != second["object_id"] or not {first["role"], second["role"]} <= {"worktop", "fixed_open_shelf"}:continue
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
    retained_existing=[]
    for group in list(accepted):
        if group["role"] != "fixed_open_shelf":
            continue
        # Supplementary review has provisional roles. Explicit moving-shelf
        # evidence cannot become a new fixed board; leave it to typed Front.
        from use_cases.manufacturing_lexicon import lookup
        descriptions=[" ".join(str(o["source"].get(key) or "") for key in ("source_text", "evidence"))
            for surface in group["surfaces"] for o in surface.get("supporting_observations", ())
            if o["role"] not in {"linked_view_context", "native_footprint_candidate"}
            and (o["source"].get("source_text") or o["source"].get("evidence"))]
        def explicit_moving(text):
            return ("part.pullout_shelf" in {row["id"] for row in lookup(text)}
                    and not re.search(r"\b(?:not|without|fixed)\b|לא\s|без\s", text, re.I))
        if descriptions and all(explicit_moving(text) for text in descriptions):
            accepted.remove(group)
            rejected.append({"reason":"moving_shelf_evidence_cannot_create_fixed_shelf", "supplied":group})
            continue
        matches=[]
        for scope in [*(parts or {}).get("objects", {}).get(group["object_id"], {}).get("blocks", ())]:
            for existing in scope["parts"]:
                if existing["role"] != "pull_out_shelf" or not existing.get("instance_ref"):
                    continue
                vid,_,cid=existing["instance_ref"].partition(":")
                view=(views or {}).get(vid)
                native=next((c["bbox"] for c in (view or {}).get("candidates", ()) if c["id"]==cid),None)
                if not native:
                    continue
                from use_cases.estimation_v9_inventory import page_box
                target=page_box(native,view,size=(view["width"],view["height"]))
                for surface in group["surfaces"]:
                    for observation in surface["observations"]:
                        source=observation["source"]
                        if source["view_id"] != vid:
                            continue
                        box=source["bbox_normalized"]
                        overlap=max(0,min(box[2],target[2])-max(box[0],target[0]))*max(0,min(box[3],target[3])-max(box[1],target[1]))
                        area=(target[2]-target[0])*(target[3]-target[1])
                        if area>0 and overlap/area>.8:
                            matches.append({"instance_ref":existing["instance_ref"],"owner_id":scope.get("block_id",scope.get("id"))})
        if matches:
            accepted.remove(group)
            retained_existing.append({"component_id":group["id"],"object_id":group["object_id"],
                "role":"pull_out_shelf","parts":matches,
                "sources":[o["source"] for surface in group["surfaces"]
                           for o in surface.get("supporting_observations", ()) if o["role"] != "linked_view_context"]})
    used={o["id"] for group in accepted for surface in group["surfaces"]
          for o in surface.get("supporting_observations",surface["observations"])}
    evidence_ids = {key for key, value in observed.items() if value["role"] != "linked_view_context"}
    return {"version":VERSION,"components":accepted,"audit":{"limit":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
        "shelf_surface_limit": MAX_SHELF_SURFACES, "retained_existing_parts": retained_existing,
        "observations":len(evidence_ids),"represented":len(used & evidence_ids),
        "linked_context_views": len(observed) - len(evidence_ids),
        "unassigned_observation_ids":sorted(evidence_ids-used),
        "rejected":rejected,"status":"partial" if rejected or evidence_ids-used else "bound"}}


def _same_elevation_shelf_observation(first, second):
    """A corrective frame is not an extra shelf of the same source observation.

    Distinct shelf planes in one elevation have distinct regions. Shared whole
    view context alone never proves identity, and Top overlap alone never merges
    shelves at different heights.
    """
    if first["role"] != "fixed_open_shelf" or second["role"] != "fixed_open_shelf":
        return False
    def support(group):
        return {o["id"] for surface in group["surfaces"]
                for o in surface.get("supporting_observations", ())
                if o["role"] != "linked_view_context"}
    if not support(first) & support(second):
        return False
    elevations = {"Front elevation", "Rear view", "Side view", "Section"}
    for a in (o["source"] for surface in first["surfaces"] for o in surface["observations"]):
        for b in (o["source"] for surface in second["surfaces"] for o in surface["observations"]):
            if a["view_id"] != b["view_id"] or a.get("projection") not in elevations:
                continue
            x,y=a["bbox_normalized"],b["bbox_normalized"]
            if min(x[2],y[2]) > max(x[0],y[0]) and min(x[3],y[3]) > max(x[1],y[1]):
                return True
    return False


def _same_physical_component(first, second):
    """Small crop adjustments do not create a new material owner during repair."""
    if (first["object_id"],first["role"]) != (second["object_id"],second["role"]):return False
    if _same_elevation_shelf_observation(first, second):
        return True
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


def resolve(invoke,input_rows,analyze,inventory,views,images,geometry,request,payload, *, parts=None, captions=None):
    if len(inventory['objects']) > 1:
        # This stage runs after the other model pools have joined. Independent
        # locked objects share the existing bounded three-request pattern;
        # a linked multi-page object is never split into separate guesses.
        from concurrent.futures import ThreadPoolExecutor
        def resolve_object(index, oid):
            owned = {vid: view for vid, view in views.items() if view['object_id'] == oid}
            scoped_inventory = {**inventory, 'objects': {oid: inventory['objects'][oid]},
                'sheets': [{**sheet, 'views': [view for view in sheet.get('views', ()) if view['id'] in owned]}
                           for sheet in inventory.get('sheets', ())]}
            scoped_analyze = {**analyze, 'understanding': {oid: analyze.get('understanding', {}).get(oid, {})},
                              'islands': {vid: projection for vid, projection in analyze.get('islands', {}).items() if vid in owned}}
            return resolve(lambda stage, params, bind: invoke(f'{stage}-object-{index:03d}', params, bind),
                [row for row in input_rows if row['input_payload']['object']['object_id'] == oid], scoped_analyze,
                scoped_inventory, owned, {vid: images[vid] for vid in owned},
                {**geometry, 'objects': {oid: geometry['objects'][oid]}}, request, payload,
                parts={**parts, 'objects': {oid: parts['objects'][oid]}} if parts else None,
                captions={vid:value for vid,value in (captions or {}).items() if vid in owned})
        jobs = list(enumerate(sorted(inventory['objects']), 1))
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = [pool.submit(resolve_object, *job) for job in jobs]
            results = [future.result() for future in futures]
        audits = {oid: result['audit'] for (_, oid), result in zip(jobs, results, strict=True)}
        audit = {'limit': MAX_COMPONENTS, 'limit_scope': 'per_locked_object', 'objects': audits,
                 'max_corrective_calls': MAX_CORRECTIVE_CALLS,
                 'corrective_calls': sum(row.get('corrective_calls', 0) for row in audits.values()),
                 'status': 'partial' if any(row.get('status', 'bound') != 'bound' for row in audits.values()) else 'bound'}
        for key in ('rejected', 'retained_existing_parts', 'initial_issues', 'remaining_issues'):
            audit[key] = [item for row in audits.values() for item in row.get(key, ())]
        return {'version': VERSION, 'components': [component for result in results for component in result['components']],
                'audit': audit}
    views = {vid: {**view, 'view_id':vid, "projection": analyze.get("islands", {}).get(vid)} for vid,view in views.items()}
    for vid,view in views.items():
        rectangles=dimension_rectangles(view,geometry['objects'][view['object_id']]['printed_dimensions'].get(vid,()))
        if rectangles:
            view['source_contours']=[*view.get('source_contours',()),*rectangles]
    ledger=source_ledger(input_rows,inventory["objects"])
    required={oid:u.get("source_requirements",[]) for oid,u in analyze.get("understanding",{}).items()}
    active={oid for oid,rows in required.items() if any(r.get("polarity")=="required" and r.get("scope")!="unresolved"
            and r["kind"] in {"material","operation","dimension"} and set(r["roles"]) & {"tabletop","shared_worktop","fixed_open_shelf","led_strip_run"} for r in rows)}
    required_roles={oid:sorted({"worktop" if role in {"tabletop","shared_worktop"} else role
        for r in rows if r.get("polarity")=="required" and r.get("scope")!="unresolved"
        for role in r.get("roles",()) if role in {"tabletop","shared_worktop","fixed_open_shelf"}})
        for oid,rows in required.items() if oid in active}
    all_observations = candidates(inventory, views)
    for row in all_observations.values():
        if row["role"] in {"worktop", "fixed_open_shelf"}:
            oid = row["object_id"]
            aliases = {"tabletop", "shared_worktop"} if row["role"] == "worktop" else {"fixed_open_shelf"}
            scoped = [r for r in required.get(oid, ()) if set(r.get("roles", ())) & aliases]
            if scoped and not any(r.get("polarity") == "required" and r.get("scope") != "unresolved" for r in scoped):
                continue  # Excluded, alternative or unresolved text cannot authorize fabrication.
            active.add(oid)
            # Page-review roles are discovery candidates, not mandatory parts.
            # Only explicit scoped source requirements mandate a physical role.
    observed={i:r for i,r in all_observations.items() if r["object_id"] in active}
    if not observed:
        audit={"limit":MAX_COMPONENTS,"observations":0,"represented":0,"unassigned_observation_ids":[]}
        if any(required_roles.values()):
            audit.update(required_roles_by_object=required_roles,status="source_observations_unavailable")
        return {"version":VERSION,"components":[],"audit":audit}
    ledger = {oid: text for oid, text in ledger.items() if oid in active}
    required = {oid: rows for oid, rows in required.items() if oid in active}
    anchors={r["source_id"]:{**r,"object_id":oid} for oid,obj in geometry["objects"].items()
             if oid in active for rows in obj["printed_dimensions"].values() for r in rows}
    system="""Bind manufacturing source notes to supplied physical component observations.
Each object_id is ONE physical commercial object with linked views. Identity is locked.
An observation with annotation_id and tips already has a bound named carrier
from the first caption reader. This source identity is LOCKED. Do not reread its
caption ID or guess another target. Complete plan/dimension binding for that
native target; a different label or neighboring wing cannot replace it.
Each surface MUST locate its own physical_source. Prefer the exact candidate_ids
in native_geometry for the actual slab EDGE on an elevation. Set bbox_crop_1000
to null when citing native IDs; the code reads their true boundary. For raster
or unclosed evidence use a tight 0-1000 box around the material, not its caption.
Separately supply plan_source for the SAME physical surface on Top view:
EITHER {view_id,candidate_ids} for exact native contours OR
{view_id,polygon_crop_1000} for a traced image boundary. Never return both forms.
Use native IDs only when they trace this surface's own footprint. If its boundary
is dashed, occluded or raster-only, trace that boundary in polygon_crop_1000.
Keep curves/chamfers/concavity. No bbox substitutes.
Use null plan_source when the footprint cannot be proved. A full cabinet plane
is not automatically a worktop. A partial footprint cannot borrow the whole-plan
dimension: bound span endpoints must belong to this specific physical contour.
These physical regions own the material quantity. observation_ids are supporting
source context and can be shared ONLY when distinct primary physical regions prove
distinct components. A shared plan footprint is not two separately owned surfaces.
For an upper floating shelf and lower worktop prefer their different HEIGHTS in
an elevation as primary regions; use their Top view as supporting context.
On an elevation the physical_source must tightly enclose the actual visible
slab edge, usually a narrow strip. Its vertical extent is thickness, NEVER plan
depth, surface area, a caption region or the installation-height dimension.
Only Top/plan can provide a full plan outline. Notes in other views remain
valid dimension/material evidence; their text boxes are not physical surfaces.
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
primary_caption_views_by_role identifies direct named caption evidence. Anchor
the physical carrier in its caption's source view (including axonometric), then
read its plan/dimensions from linked views. Generic inventory-check lines cannot
override a caption's carrier or move a right-hand shelf into a different wing.
When a named caption has a native leader in native_leaders, use its exact
leader_id (view-xxx:Ayy) and tip_index in physical_source. Set candidate_ids=[]
and bbox_crop_1000=null. The code follows the existing native arrow to its actual
target; do not guess a new contour ID. This is the SAME leader evidence used by
Front. Select the caption matching the named part, not a nearby lighting label.
Use null leader_id/tip_index when there is no confirmed native leader.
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
Graphical thickness dimensions need not contain the word 'thickness'. A bare
numeral beside opposed ticks/arrows spanning a thin slab edge is valid when
same-view unit anchors and that native edge corroborate it. Locate the actual
printed numeral, not the slab/caption box. All text boxes stay within 0-1000.
For a named shelf, follow its locked caption target through the linked views
before choosing dimensions. On a return/side wing the relevant shelf can be
seen in Side view and as a rotated footprint in Top view. Front-bay widths of
a different wing cannot supply its length. Use the footprint's own long/short
axes and their dimension endpoints, irrespective of page orientation.
Do not confuse radius, depth and thickness. Use null bbox_crop_1000 for existing refs.
Different depth notes belong to separate surfaces. Never resolve them by averaging.
No prices, new objects, default dimensions, unsupported seams or invented materials.
Return only the supplied structured output schema. Its bounds are authoritative:
at most """+str(MAX_COMPONENTS)+""" components, """+str(MAX_SURFACES)+""" surfaces per component,
"""+str(MAX_NOTES)+""" notes and """+str(MAX_OBSERVATIONS)+""" observations per surface.
"""
    from tools.estimation_horizontal_instructions import horizontal_instructions
    physical_roles = {role for roles in required_roles.values() for role in roles} | {
        row["role"] for row in observed.values() if row["role"] in {"worktop", "fixed_open_shelf"}}
    system += horizontal_instructions(worktop="worktop" in physical_roles, shelf="fixed_open_shelf" in physical_roles)
    system += """
OUTPUT ADAPTER FOR THIS EXISTING STAGE:
Return only the supplied component schema. One fixed_open_shelf component is ONE
physical shelf, with exactly one surface. For stacked shelves return separate
components with distinct elevation regions; a common Top view is supporting context.
A worktop can retain several distinct surfaces, at most """ + str(MAX_SURFACES) + """.
Use linked-view context IDs to read ALL owned views, never as material quantity.
dimension_notes has the exact keys length, width and thickness, each holding
ONE source note or null. Never copy another component's depth onto this surface.
Read the caption's named carrier, its leader and elevation height before choosing
a dimension. Conflicting values are not extra notes or an instruction to split
a shelf: keep that axis null until its physical owner can be resolved.
Page-review observations are provisional. Reject/reinterpret a mislabeled shelf
or worktop using the images; a whole shelving unit is not one shelf plane.
Open shelves may be PARTS WITHIN A CARCASS, not independent wall-hung products.
Keep their owning block/assembly; do not add wall fixings merely for being open.
Existing carcass_top/carcass_bottom parts are context: do not invent an additional
worktop or shelf for the same visible panel unless a distinct extra part is shown
or explicitly specified. Do not modify those existing carcass/front parts.
Do not infer a whole-view rectangle to be a panel. Keep source requirements and
existing worktop_outline/worktop_cutouts intact for their established consumers.
Do not create prices, labor, appliances for supply, or unrelated carcass/front edits.
For dimension_notes, source_ref is an exact OCR ledger reference containing the
verbatim quote, a supplied dimension anchor ID, or image:<view_id> for a note
read from the pixels. Observation IDs are not dimension sources. If an OCR block
does not contain the quoted depth/thickness text, use image:<view_id> and locate
that printed text in bbox_crop_1000; do not cite a nearby OCR block or panel box.
"""
    existing_horizontal = {oid: [{"role": p["role"], "owner": scope.get("block_id", scope.get("id")),
        "dimensions": {axis: {key: value[key] for key in ("mm", "basis", "refs") if key in value}
                       for axis, value in p.get("dimensions", {}).items()}, "instance_ref": p.get("instance_ref")}
        for scope in [*obj.get("blocks", ()), *obj.get("shared_parts", ())]
        for p in scope["parts"] if p["role"] in {"carcass_top", "carcass_bottom", "cabinet_shelf", "fixed_open_shelf", "pull_out_shelf", "shared_worktop"}]
        for oid,obj in (parts or {}).get("objects", {}).items() if oid in active}
    from use_cases.estimation_geometry_scale import corroborated_scale
    calibrations = {vid: corroborated_scale(view, geometry['objects'][view['object_id']]['printed_dimensions'])
                    for vid,view in views.items() if view['object_id'] in active}
    caption_views={row['source']['view_id'] for row in observed.values() if row.get('named_carrier')}
    native_geometry = {vid: {'object_id': view['object_id'], 'projection': view.get('projection'),
        'calibration': {'mm_per_pixel':calibrations[vid][0], 'source_ref':calibrations[vid][1]['source_id']}
                       if calibrations[vid] else None,
        'candidates': [{'id': c['id'], 'bbox_crop_1000': [round(n*1000/view['width' if i%2==0 else 'height'], 2)
                                                       for i,n in enumerate(c['bbox'])],
                        'bbox_span_mm': [round((c['bbox'][i+2]-c['bbox'][i])*calibrations[vid][0],2) for i in (0,1)]
                                       if calibrations[vid] else None,
                        'boundary_kind':c.get('geometry_basis','native_closed_face')}
                       for c in [*view.get('candidates', ()), *view.get('source_contours', ())]]}
        for vid,view in views.items() if view['object_id'] in active
        and (view.get('projection') in {'Top view','Front elevation','Rear view','Side view','Section'} or vid in caption_views)}
    primary_caption_views={role:sorted({row['source']['view_id'] for row in observed.values()
                                      if row['role']==role and row.get('named_carrier')}) for role in ROLES}
    from tools.probe_estimation_v8_3 import leader_packet
    native_leaders={vid:{'object_id':view['object_id'],'leaders':leader_packet(view)} for vid,view in views.items()
                    if view.get('arrows') and vid in native_geometry}
    base_context={"source_text":ledger,"source_requirements":required,"observations":observed,
                  "normalized_dimension_anchors":anchors,"projections":analyze["islands"],
                  "existing_horizontal_parts": existing_horizontal, 'native_geometry': native_geometry,
                  'native_leaders':native_leaders,
                  'primary_caption_views_by_role':primary_caption_views}
    # The first reader's proven target is explicit context for the model too,
    # rather than only a downstream correction of its guessed carrier.
    base_context['locked_caption_targets']=[{
        'observation_id':row['id'],'object_id':row['object_id'],'role':row['role'],
        'view_id':row['source']['view_id'],'leader_id':row['source']['view_id']+':'+row['source']['annotation_id'],
        'tips':row['source']['tips']}
        for row in observed.values() if row.get('named_carrier') and row['role'] in ROLES
        and row['source'].get('annotation_id') and row['source'].get('tips')]
    def source_readings(group):
        rows=[]
        for surface in group.get('surfaces',()):
            dimensions,notes={},[]
            for note in surface.get('dimension_notes',()):
                measured,_=_note_dimensions([note],group['object_id'],surface['observation_ids'],observed,ledger,anchors)
                if measured:
                    dimensions.update(measured);notes.append(deepcopy(note))
            for axis in DIMENSION_AXES:
                values={n['number']*{'mm':1,'cm':10,'m':1000}[n['unit']] for n in notes if n.get('axis')==axis}
                if len(values)>1:
                    dimensions.pop(axis,None);notes=[n for n in notes if n.get('axis')!=axis]
            rows.append({'dimensions':dimensions,'dimension_notes':notes,
                         'physical_source':deepcopy(surface.get('physical_source')),
                         'plan_source':deepcopy(surface.get('plan_source'))})
        return rows

    def preserve_source_readings(group, readings, *, frozen):
        group=deepcopy(group)
        def key(source):
            if not source:
                return None
            return json.dumps({**source,**({'candidate_ids':sorted(source['candidate_ids'])} if source.get('candidate_ids') else {})},sort_keys=True)
        for old in readings:
            if not old['dimension_notes']:
                continue
            matches=[surface for surface in group['surfaces'] if any(
                key(old.get(field)) is not None and key(old.get(field))==key(surface.get(field))
                for field in ('physical_source','plan_source'))]
            if not matches and len(readings)==len(group['surfaces'])==1:
                matches=group['surfaces']
            if len(matches)!=1:
                raise ValueError('Repair lost or ambiguously reassigned valid source readings')
            surface=matches[0]
            for note in old['dimension_notes']:
                axis=note['axis'];new=[n for n in surface['dimension_notes'] if n.get('axis')==axis]
                if not new:
                    surface['dimension_notes'].append(deepcopy(note));continue
                numbers=[n.get('number')*{'mm':1,'cm':10,'m':1000}[n['unit']]
                         for n in new if type(n.get('number')) in (int,float) and n.get('unit') in {'mm','cm','m'}]
                canonical,_=_note_dimensions(new,group['object_id'],surface['observation_ids'],observed,ledger,anchors)
                if axis in canonical:
                    numbers=[canonical[axis]['mm']]
                if len(numbers)!=len(new) or any(abs(n-old['dimensions'][axis]['mm'])>.01 for n in numbers):
                    # A literal in a rejected component is a DOCUMENT fact,
                    # not yet proof of this physical owner's dimension. Allow
                    # a different source only when its new bound plan proves
                    # the old value belonged elsewhere and the new one fits.
                    permitted=False
                    if not frozen and surface.get('plan_source'):
                        plan=bind_source_contour(surface['plan_source'],views,group['object_id'],plan=True)
                        measured,_=_note_dimensions(new,group['object_id'],surface['observation_ids'],observed,ledger,anchors)
                        native=bind_source_contour(surface['physical_source'],views,group['object_id']) if surface.get('physical_source',{}).get('candidate_ids') else None
                        if axis in measured and any((n.get('source_ref'),n.get('quote'))!=(note['source_ref'],note['quote']) for n in new):
                            try:
                                _validate_dimension_carrier({axis:old['dimensions'][axis]},plan,None,views,anchors)
                            except ValueError:
                                _validate_dimension_carrier({axis:measured[axis]},plan,native,views,anchors)
                                permitted=True
                    if permitted:
                        rebound_source_readings.append({'axis':axis,'old_mm':old['dimensions'][axis]['mm'],
                            'new_mm':measured[axis]['mm'],'reason':'new_source_bound_to_corrected_physical_carrier'})
                        continue
                    raise ValueError('Repair changed or invalidated a valid source reading for '+axis)
                # The axis is outside repair authority. Keep the ORIGINAL
                # source proof even if the model recopies its number under
                # an invalid/new OCR ref. A good geometric repair survives.
                if new != [note]:
                    retained_source_readings.append({'axis':axis,'mm':old['dimensions'][axis]['mm'],
                        'source_ref':note['source_ref'],'reason':'original_source_proof_retained'})
                surface['dimension_notes']=[n for n in surface['dimension_notes'] if n.get('axis')!=axis]+[deepcopy(note)]
        return group

    raw_attempts=[]
    retained_source_readings=[]
    rebound_source_readings=[]
    def call(stage,context,validator, *, wire_schema=None, system_override=None):
        content=[payload(context)]
        packet_observations = context["observations"]
        packet_views = sorted({r["source"]["view_id"] for r in packet_observations.values()})
        packet_objects = {r["object_id"] for r in packet_observations.values()}
        for vid in packet_views:
            if views[vid].get('projection') == 'Top view' and (
                    views[vid].get('candidates') or views[vid].get('source_contours')):
                from base64 import b64decode
                from io import BytesIO
                from PIL import Image
                from tools.probe_estimation_v7_4_visual_front import contour_map, image_block
                clean=images[vid][:2]
                with Image.open(BytesIO(b64decode(clean[1]['source']['data']))) as image:
                    mapped,_=contour_map(image,[*views[vid].get('candidates',()),*views[vid].get('source_contours',())])
                content.extend([*clean,{'type':'text','text':vid+': same source with closed and periodic hidden contour IDs.'},image_block(mapped)])
            elif vid in (captions or {}) and vid in caption_views:
                from tools.probe_estimation_v7_4_visual_front import image_block
                content.extend([*images[vid][:2],{'type':'text','text':vid+': indexed closeups of the actual printed captions. Axx IDs are the SAME native leader IDs in native_leaders.'},
                                image_block(captions[vid][0])])
            elif vid in context.get('native_leaders',{}):
                from base64 import b64decode
                from tools.probe_estimation_v8_3 import typed_map
                content.extend([*images[vid][:2],{'type':'text','text':vid+': same source with native caption leader IDs Axx and contour IDs.'},
                    typed_map(views[vid],b64decode(images[vid][1]['source']['data']),context['native_leaders'][vid]['leaders'])])
            else:
                content.extend(images[vid] if context.get('native_geometry', {}).get(vid, {}).get('candidates')
                               else images[vid][:2])
            targets=[row for row in context.get('locked_caption_targets',()) if row['view_id']==vid]
            bands=dimension_detail_bands(views[vid])
            if targets or bands:
                from base64 import b64decode
                from io import BytesIO
                from PIL import Image
                from tools.probe_estimation_v7_4_visual_front import contour_map, image_block
                with Image.open(BytesIO(b64decode(images[vid][1]['source']['data']))) as clean:
                    ids={ident for row in targets for tip in row['tips'] for ident in tip.get('contours',())}
                    selected=[c for c in views[vid].get('candidates',()) if c['id'] in ids]
                    if selected:
                        from PIL import ImageDraw,ImageFont
                        marked=clean.convert('RGB');draw=ImageDraw.Draw(marked,'RGBA')
                        for contour in selected:
                            points=[tuple(p) for p in contour['polygon']]
                            draw.polygon(points,fill=(221,89,12,75))
                            draw.line(points+points[:1],fill=(190,70,5,255),width=3)
                            draw.text((contour['bbox'][0],max(0,contour['bbox'][1]-20)),
                                      'LOCKED '+contour['id'],font=ImageFont.load_default(size=16),
                                      fill=(150,45,0,255),stroke_width=2,stroke_fill=(255,255,255,255))
                        mapped=BytesIO();marked.save(mapped,format='PNG')
                        content.extend([{'type':'text','text':vid+': LOCKED named physical targets only, filled orange. Follow these highlighted native contours into the corresponding wing/level in linked views. Caption closeups do not replace these physical targets.'},image_block(mapped.getvalue())])
                    for box in bands:
                        global_box=[round(n*1000/views[vid]['width' if i%2==0 else 'height'],2) for i,n in enumerate(box)]
                        detail=clean.crop(box);detail=detail.resize((detail.width*2,detail.height*2))
                        encoded=BytesIO();detail.save(encoded,format='PNG')
                        content.extend([{'type':'text','text':vid+': enlarged native thin-edge dimension strip, crop bounds in the ORIGINAL 0-1000 view frame '+json.dumps(global_box)+'. Read printed stock-thickness ticks/numerals here; return text coordinates in that ORIGINAL view frame, not this strip frame. A height or clearance dimension is not stock thickness.'},image_block(encoded.getvalue())])
        from agents.anthropic_adapter import strip_schema_for_claude
        response_schema = deepcopy(wire_schema) if wire_schema is not None else schema()
        arrays = ([response_schema['properties']['repairs']['items']['properties']['components']]
                  if 'repairs' in response_schema['properties'] else [response_schema['properties']['components']])
        refs = sorted({ref for text in context["source_text"].values() for ref in text}
                      | {"image:" + vid for vid in packet_views}
                      | {ref for ident in context["normalized_dimension_anchors"] for ref in (ident, "dimension:" + ident)})
        for rows in arrays:
            branches = rows['items']['anyOf']
            branch = deepcopy(branches[0])
            branch['properties']['role']['enum'] = sorted({role for item in branches for role in item['properties']['role']['enum']})
            rows['items'] = branch
            fields = branch["properties"]
            fields["object_id"]["enum"] = sorted(set(fields["object_id"].get('enum', packet_objects)) & packet_objects)
            fields["role"]["enum"] = [r for r in fields["role"]["enum"]
                                      if r != "led_strip_run" or any(o["role"] == "lighting" for o in packet_observations.values())]
            surface = fields["surfaces"]["items"]["properties"]
            surface["observation_ids"]["items"]["enum"] = sorted(packet_observations)
            surface["physical_source"]["properties"]["view_id"]["enum"] = packet_views
            surface.pop('elevation_source')
            branch['properties']['surfaces']['items']['required'].remove('elevation_source')
            leader_ids=sorted(vid+':'+ident for vid,row in context.get('native_leaders',{}).items() for ident in row['leaders'])
            if leader_ids:
                surface['physical_source']['properties']['leader_id']['anyOf'][0]['enum']=leader_ids
            else:
                surface['physical_source']['properties']['leader_id']={'type':'null'}
                surface['physical_source']['properties']['tip_index']={'type':'null'}
            native_ids = sorted({c['id'] for row in context.get('native_geometry', {}).values() for c in row['candidates']})
            if native_ids:
                surface['physical_source']['properties']['candidate_ids']['items']['enum'] = native_ids
            else:
                surface['physical_source']['properties']['candidate_ids']['maxItems'] = 0
            plan_views = [vid for vid in packet_views if context['projections'].get(vid) == 'Top view']
            if plan_views:
                plan_fields = surface['plan_source']['anyOf'][0]['properties']
                plan_fields['view_id']['enum'] = plan_views
                surface['plan_source']['anyOf'][1]['properties']['view_id']['enum'] = plan_views
                plan_ids = sorted({c['id'] for vid,row in context.get('native_geometry', {}).items()
                                   if vid in plan_views for c in row['candidates']})
                if plan_ids:
                    plan_fields['candidate_ids']['items']['enum'] = plan_ids
                else:
                    plan_fields['candidate_ids']['maxItems'] = 0
            else:
                surface['plan_source'] = {'type': 'null'}
            note_fields = deepcopy(surface['dimension_notes']['items']['properties'])
            note_fields.pop('axis')
            note_fields['source_ref']['enum'] = refs
            note = {'type': 'object', 'properties': note_fields, 'required': list(note_fields), 'additionalProperties': False}
            response_schema.setdefault('$defs', {})['dimension_note'] = note
            surface['dimension_notes'] = {'type': 'object', 'properties': {
                axis: {'anyOf': [{'$ref': '#/$defs/dimension_note'}, {'type': 'null'}]} for axis in DIMENSION_AXES},
                'required': list(DIMENSION_AXES), 'additionalProperties': False}
        instructions=system_override or system
        params=request(instructions,content,max_tokens=9000)
        params["output_config"]["format"]={"type":"json_schema","schema":strip_schema_for_claude(response_schema)}
        def validate(raw):
            normalized = normalize_component_notes(raw)
            raw_attempts.append(deepcopy(normalized))
            return validator(normalized)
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
        result=call("manufacturing-source-components",base_context,lambda raw:bind(raw,observed,ledger,anchors,views,parts=parts))
        initial_raw=raw_attempts[-1]
    except (ValueError,RuntimeError,TimeoutError,APIError) as exc:
        result={"version":VERSION,"components":[],"audit":{"limit":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
            "observations":len(observed),"represented":0,"unassigned_observation_ids":sorted(observed),
            "status":"binding_failed","error":str(exc),"rejected":[{"reason":str(exc)}]}}
        initial_raw=raw_attempts[-1] if raw_attempts else {"components":[]}
        if not raw_attempts:
            pending = issues(result)
            result['audit'].update(required_roles_by_object=required_roles, initial_issues=pending, remaining_issues=pending,
                                   max_corrective_calls=MAX_CORRECTIVE_CALLS, corrective_calls=0, correction_attempted=False)
            return result  # No semantic response exists to repair; do not repeat a transport/grammar failure.
    initial_issues = issues(result)
    accepted_ids = {component['id'] for component in result['components']}
    original_groups = initial_raw.get('components', ()) if isinstance(initial_raw, dict) else ()
    if len(original_groups) > MAX_COMPONENTS:
        original_groups = ()  # Preserve the explicit contract error; never truncate a BOM.

    def identity(raw_group):
        item = bind({'components': [raw_group]}, observed, ledger, anchors, views, parts=parts)
        return item['components'][0] if len(item['components']) == 1 else None

    originals = [(deepcopy(group), identity(group)) for group in original_groups]
    protected, targets, baseline = [], {}, {}
    for index, (group, bound) in enumerate(originals):
        if (not isinstance(group, dict) or not isinstance(group.get('surfaces'), list)
                or any(not isinstance(surface, dict) or not isinstance(surface.get('dimension_notes'), list)
                       for surface in group['surfaces'])):
            continue
        oid, role = group.get('object_id'), group.get('role')
        if oid not in active or role not in ROLES:
            continue
        check = bind({'components': [group]}, observed, ledger, anchors, views, parts=parts)
        bad_notes = [row.get('supplied') for row in check['audit']['rejected']
                     if row.get('reason') in {'unbound_component_dimension_note', 'invalid_dimension_note',
                                             'printed_number_or_explicit_unit_missing', 'thickness_label_missing',
                                             'dimension_carrier_unresolved'}]
        cleaned = deepcopy(group)
        for surface in cleaned['surfaces']:
            surface['dimension_notes'] = [note for note in surface['dimension_notes'] if note not in bad_notes]
        clean_bound = identity(cleaned)
        axes = ('length',) if role == 'led_strip_run' else ('length', 'width')
        complete = (clean_bound is not None and all(
            all(_measure_surface(surface, oid, analyze, views, geometry).get(axis, {}).get('mm') for axis in axes)
            for surface in clean_bound['surfaces']))
        if bound and bound['id'] in accepted_ids:
            baseline[bound['id']] = cleaned
            if complete:
                protected.append(cleaned)
                continue
        if role == 'led_strip_run' and not any(row['role'] == 'lighting' and row['object_id'] == oid for row in observed.values()):
            continue
        target_id = (bound['id'] if bound else 'unresolved-' + sha256(
            json.dumps([index, group], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20])
        diagnostics = [{'reason': row['reason']} for row in check['audit']['rejected']]
        for axis in DIMENSION_AXES:
            values = {note['number'] * {'mm': 1, 'cm': 10, 'm': 1000}[note['unit']]
                      for surface in cleaned['surfaces'] for note in surface['dimension_notes']
                      if note.get('axis') == axis and type(note.get('number')) in (int, float)
                      and note.get('unit') in {'mm', 'cm', 'm'}}
            if len(values) > 1:
                diagnostics.append({'reason': 'conflicting_axis_values', 'axis': axis, 'values_mm': sorted(values)})
        targets[target_id] = {'object_id': oid, 'role': role, 'previous_component': cleaned, 'diagnostics': diagnostics,
                              'source_readings':source_readings(cleaned),
                              'previous_bound': clean_bound, 'baseline_id': bound['id'] if bound and bound['id'] in accepted_ids else None}
    for oid, roles in required_roles.items():
        for role in roles:
            if any(target['object_id'] == oid and target['role'] == role for target in targets.values()):
                continue
            if any(component['object_id'] == oid and component['role'] == role for component in result['components']):
                continue
            targets[f'missing:{oid}:{role}'] = {'object_id': oid, 'role': role, 'previous_component': None,
                                               'diagnostics': [{'reason': 'required_physical_component_missing'}],
                                               'source_readings':[],
                                               'previous_bound': None, 'baseline_id': None}

    # Canonical measured components have no need for a second model reading.
    # Invalid redundant notes remain in initial_issues, not in the editable set.
    result = bind({'components': list(baseline.values())}, observed, ledger, anchors, views, parts=parts)
    calls = 0
    repair_rejections, ignored_frozen, applied = [], [], []
    protected_bounds = [identity(group) for group in protected]
    if targets and len(targets) <= MAX_COMPONENTS:
        repair_objects = {target['object_id'] for target in targets.values()}
        packet = {key: {ident: value for ident, value in base_context[key].items()
                        if (ident in repair_objects if key in {'source_text', 'source_requirements', 'existing_horizontal_parts'}
                            else value['object_id'] in repair_objects)}
                  for key in ('source_text', 'source_requirements', 'existing_horizontal_parts', 'observations', 'normalized_dimension_anchors', 'native_geometry', 'native_leaders')}
        repair_views = {row['source']['view_id'] for row in packet['observations'].values()}
        packet['projections'] = {vid: projection for vid, projection in base_context['projections'].items() if vid in repair_views}
        packet['primary_caption_views_by_role']=base_context['primary_caption_views_by_role']
        if base_context['locked_caption_targets']:
            packet['locked_caption_targets']=[row for row in base_context['locked_caption_targets']
                                              if row['object_id'] in repair_objects]
            # A target-only correction is not another discovery pass. Keep
            # uncaptioned review hypotheses in the original inventory, rather
            # than letting one redirect this already locked named carrier.
            locked_roles={(row['object_id'],row['role']) for row in packet['locked_caption_targets']}
            packet['observations']={ident:row for ident,row in packet['observations'].items()
                if (row['object_id'],row['role']) not in locked_roles or row.get('named_carrier')
                or row['source'].get('source_text')}
        packet['repair_targets'] = {ident: {key: target[key] for key in ('object_id', 'role', 'previous_component', 'diagnostics')}
                                    for ident, target in targets.items()}
        for ident,target in targets.items():
            packet_target=packet['repair_targets'][ident]
            packet_target['source_readings_to_keep']=[{'surface_index':i,'dimensions_mm':{
                axis:value['mm'] for axis,value in row['dimensions'].items()},'dimension_notes':row['dimension_notes']}
                for i,row in enumerate(target['source_readings'])]
            packet_target['readings_have_bound_physical_owner']=target['previous_bound'] is not None
            packet_target['elevation_edge_options']=[source_edge_choices(row['physical_source'],views,row['dimensions'],anchors)
                                                    for row in target['source_readings']]
            if target['previous_component']:
                clean=deepcopy(target['previous_component'])
                for index,(surface,row) in enumerate(zip(clean['surfaces'],target['source_readings'],strict=True)):
                    physical=surface.get('physical_source')
                    known=target.get('previous_bound')
                    if known and index<len(known['surfaces']):
                        proof=next((o['source'].get('native_caption_link') for o in known['surfaces'][index]['observations']
                                    if o['source'].get('native_caption_link')),None)
                        if proof:
                            surface['physical_source']={'view_id':proof['leader_id'].split(':A')[0],
                                'leader_id':proof['leader_id'],'tip_index':proof['tip_index'],'candidate_ids':[],
                                'bbox_crop_1000':None}
                            packet_target.setdefault('bound_named_carriers',[]).append(proof)
                            physical=None
                    if physical and physical.get('candidate_ids'):
                        contour=bind_source_contour(physical,views,target['object_id']);view=views[physical['view_id']]
                        surface['physical_source']={'view_id':physical['view_id'],'bbox_crop_1000':[
                            n*1000/view['width' if i%2==0 else 'height'] for i,n in enumerate(contour['bbox_px'])]}
                    surface['dimension_notes']=row['dimension_notes']
                packet_target['previous_component']=clean
        packet['repair_contract_version'] = REPAIR_VERSION
        packet['frozen_components'] = [{'id': bound['id'], 'object_id': bound['object_id'], 'role': bound['role'],
            'surfaces': [{'physical_source': observation['source'].get('physical_source'),
                          'dimensions_mm': {axis: value['mm'] for axis, value in surface['dimensions'].items()}}
                         for surface in bound['surfaces'] for observation in surface['observations']]}
            for bound in protected_bounds if bound['object_id'] in repair_objects]
        packet['instruction'] = (
            'Repair ONLY repair_targets, returning repairs keyed by their exact target_id. '
            'This is not a second inventory extraction. Frozen components are read-only context, never output. '
            'For each target fix its missing/invalid source binding or geometry from the linked source views. '
            'Retain known physical surfaces and proved measurements; do not rewrite other components. '
            'Use a real OCR ref containing the quote, image:<view_id> with its text crop, or a supplied dimension anchor. '
            'Return an empty components list if the target cannot be resolved, not another copy of the same unresolved answer. '
            'One independently bound target retains one component; an unbound/missing-role target may resolve several distinct pieces. '
            'No new commercial objects, prices, defaults, fabricated refs or extra repair attempts.')

        def repaired(raw):
            if (not isinstance(raw, dict) or not isinstance(raw.get('repairs'), list)
                    or len(raw['repairs']) > len(targets)):
                raise ValueError('Source component repair contract is invalid')
            if sum(len(row.get('components', ())) for row in raw['repairs'] if isinstance(row, dict)) > MAX_COMPONENTS:
                raise ValueError('Source component repair limit exceeded')
            repaired_rows = {}
            for row in raw['repairs']:
                ident = row.get('target_id') if isinstance(row, dict) else None
                if ident not in targets or not isinstance(row.get('components'), list):
                    repair_rejections.append({'target_id': ident, 'reason': 'unknown_or_invalid_repair_target'})
                    continue
                repaired_rows.setdefault(ident, []).append(row)
            selected = deepcopy(baseline)
            dimension_proofs = {}
            for ident in sorted(repaired_rows):
                rows = repaired_rows[ident]
                target = targets[ident]
                if len(rows) != 1:
                    repair_rejections.append({'target_id': ident, 'reason': 'duplicate_repair_target'})
                    continue
                candidates_raw, candidates_bound = [], []
                for group in rows[0]['components']:
                    try:
                        group=preserve_source_readings(group,target['source_readings'],frozen=target['previous_bound'] is not None)
                    except (ValueError,KeyError,TypeError) as exc:
                        repair_rejections.append({'target_id':ident,'reason':str(exc)});continue
                    bound = identity(group) if isinstance(group, dict) else None
                    if bound and any(_same_physical_component(bound, frozen) for frozen in protected_bounds):
                        ignored_frozen.append({'target_id': ident, 'component_id': bound['id']})
                        continue
                    if (not bound or (bound['object_id'], bound['role']) != (target['object_id'], target['role'])):
                        repair_rejections.append({'target_id': ident, 'reason': 'invalid_component_or_foreign_repair_scope'})
                        continue
                    try:
                        if target['previous_bound']:
                            bound = _preserve_proven_dimensions(target['previous_bound'], bound)
                        axes = ('length',) if bound['role'] == 'led_strip_run' else ('length', 'width')
                        score = lambda item: sum(bool(_measure_surface(surface, item['object_id'], analyze, views, geometry)
                                                     .get(axis, {}).get('mm')) for surface in item['surfaces'] for axis in axes)
                        previous = target['previous_bound']
                        if previous and score(bound) <= score(previous):
                            raise ValueError('Repair made no measurable progress')
                    except ValueError as exc:
                        repair_rejections.append({'target_id': ident, 'reason': str(exc)})
                        continue
                    candidates_raw.append(group)
                    candidates_bound.append(bound)
                if not candidates_raw:
                    continue
                if target['previous_bound'] is not None and len(candidates_raw) != 1:
                    repair_rejections.append({'target_id': ident, 'reason': 'repair_duplicated_an_existing_target'})
                    continue
                kept = {key: group for key, group in selected.items() if key != target['baseline_id']}
                trial = bind({'components': [*kept.values(), *candidates_raw]}, observed, ledger, anchors, views, parts=parts)
                ids = {component['id'] for component in trial['components']}
                if not set(kept).issubset(ids) or not {component['id'] for component in candidates_bound}.issubset(ids):
                    repair_rejections.append({'target_id': ident, 'reason': 'repair_collides_with_retained_components'})
                    continue
                selected = kept
                for group, bound in zip(candidates_raw, candidates_bound, strict=True):
                    selected[bound['id']] = group
                    dimension_proofs[bound['id']] = bound
                applied.append(ident)
            final = bind({'components': list(selected.values())}, observed, ledger, anchors, views, parts=parts)
            for index, component in enumerate(final['components']):
                if component['id'] in dimension_proofs:
                    final['components'][index] = dimension_proofs[component['id']]
            return final

        calls = MAX_CORRECTIVE_CALLS
        try:
            result = call('manufacturing-source-components-correction', packet, repaired,
                          wire_schema=correction_schema(targets), system_override='''Resolve only the explicit repair_targets and their reported diagnostics.
Return the supplied repairs schema, keyed by exact target_id. This is a repair,
not a new inventory extraction. Frozen components are immutable context and must
not be output, remeasured, relabelled or duplicated. Read all supplied linked
views of each target, keeping the locked commercial object_id and required role.
Read caption nouns, leaders and elevation heights to distinguish neighboring
features. A nearby worktop depth is not a shelf depth. One physical shelf has
exactly ONE surface; stacked shelves require distinct components, not several
surfaces or conflicting widths inside one shelf. A compound worktop may have
distinct nonoverlapping surfaces. Inspect the specified failing axis directly.
Only Top/plan supplies the full plan footprint. On an elevation localize the
actual slab edge as a narrow strip, never its caption, height dimension or the
space over the cabinets. Its visible height is thickness, not plan depth.
physical_source uses exact native candidate_ids with null bbox_crop_1000 when
available. Read native_geometry and its neutral contour map. Fix the physical
carrier, not a correct printed measurement. A neighboring or overall span is
not the bound contour's span. plan_source is a separate Top-view footprint:
EITHER {view_id,candidate_ids} for native contours OR {view_id,polygon_crop_1000}
for a traced dashed/raster boundary. Native IDs and a traced polygon are mutually
exclusive schema variants. Retain true concavity/curvature.
Use null for an unproved plan outline. Do not copy a bbox into a fake contour.
dimension_notes has length,width,thickness keys. Each is ONE source note or null,
never a list of alternative dimensions. Return an empty components list when
the target cannot be resolved, rather than repeating the same invalid answer.
source_ref must be a supplied OCR ref containing the exact quote, image:<view_id>
with a tight text bbox, or dimension:<source_id> with its normalized anchor's
exact label/value/unit. Observation IDs never prove dimensions. Convert units
exactly. Bare image numbers require at least two consistent same-view unit anchors.
For a bare graphical thickness, cite the actual native elevation-edge candidates:
their calibrated thickness must agree with that number. A complete carcass or
two stacked bands cannot prove one slab's thickness. Never delete a valid printed
measurement just to make an unrelated contour fit. The native_geometry table
includes calibrated bbox_span_mm. A contour with a different depth/thickness
cannot become this component merely by recopying the correct caption numbers.
Native plan IDs have no polygon_crop_1000 field; traced plans have no candidate_ids.
source_readings_to_keep are already valid literal number/unit readings. Preserve
them when selecting the correct physical carrier; do not change 111 into 110,
drop a proved axis, or substitute a scaled estimate for an explicit source number.
When readings_have_bound_physical_owner is false, these readings are document
facts still awaiting correct ownership. If a reading belongs to a different
wing/component, rebind only with a DIFFERENT literal source and a Top contour
that proves both the corrected value and the old value's geometric mismatch.
Do not alter the number while retaining the old quote. A perpendicular wing's
Side view can show its true frontage and shelf edge; read all linked views.
Named caption observations establish WHICH physical carrier is being repaired.
Keep its primary identity in the supplied primary_caption_views_by_role, even
when that is an axonometric view. Read metric geometry from the linked Top and
elevations separately. A generic inventory-check shelf line must not redirect
the caption of a right-hand shelf to a left or central drawer/pull-out bank.
Prefer the matching native caption leader_id from the Axx map in physical_source;
the code resolves its target. Set candidate_ids=[] and bbox_crop_1000=null when
using a leader. tip_index selects one real target of a multi-tip label. Read the
actual caption and follow its existing arrow, not a newly guessed rectangle.
elevation_edge_options lists measured COPLANAR alternatives inside each target's
existing source region. Select one suitable group for each surface, not the
union of alternatives at different heights. Repair the wrong edge selection.
Keep distinct printed numbers attached to their own physical carriers. Do not
invent measurements, defaults, prices or parts. Retain independent known surfaces
and measurements. A target is repaired only by new source-grounded information.
''')
        except (ValueError, RuntimeError, TimeoutError, APIError) as exc:
            result['audit']['correction_error'] = str(exc)
    elif targets:
        result['audit']['correction_error'] = 'Source component repair target limit exceeded'
    result['audit'].update(repair_target_ids=sorted(targets), repaired_target_ids=list(dict.fromkeys(applied)),
                           repair_rejections=repair_rejections, ignored_frozen_repetitions=ignored_frozen,
                           retained_source_readings=list({json.dumps(row,sort_keys=True):row for row in retained_source_readings}.values()),
                           rebound_source_readings=list({json.dumps(row,sort_keys=True):row for row in rebound_source_readings}.values()),
                           repair_contract_version=REPAIR_VERSION)
    remaining=issues(result)
    result["audit"].update(required_roles_by_object=required_roles,initial_issues=initial_issues,
        remaining_issues=remaining,max_corrective_calls=MAX_CORRECTIVE_CALLS,corrective_calls=calls,
        correction_attempted=bool(calls),status="partial" if remaining else "bound")
    return result



def _measure_surface(surface,oid,analyze,views,geometry):
    from use_cases.estimation_cb_geometry_parts import dimension
    from use_cases.estimation_geometry_scale import corroborated_scale
    sizes=deepcopy(surface["dimensions"])
    plan = surface.get('plan_source')
    if plan:
        view = views[plan['view_id']]
        anchors={r['source_id']:{**r,'object_id':oid} for rows in geometry['objects'][oid]['printed_dimensions'].values() for r in rows}
        for axis,value in source_contour_dimensions(plan,{plan['view_id']:{**view,'projection':analyze['islands'][plan['view_id']]}},anchors).items():
            sizes.setdefault(axis,deepcopy(value))
        calibration = corroborated_scale(view, geometry['objects'][oid]['printed_dimensions'])
        if calibration:
            scale, anchor = calibration
            left, top, right, bottom = plan['bbox_px']
            for axis, span in zip(('length', 'width'), sorted((right-left, bottom-top), reverse=True)):
                sizes.setdefault(axis, {**dimension(round(span*scale/5)*5, 'scaled_projection', [anchor['source_id'],surface['id']]),
                    'reason': 'Calibrated extent of this bound Top-view source contour.'})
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
    for retained in binding["audit"].get("retained_existing_parts", ()):
        owners=list(dict.fromkeys(p["owner_id"] for p in retained["parts"]))
        for finding in inventory["objects"][retained["object_id"]]["source_review_findings"]:
            if finding["source"] in retained["sources"]:
                finding.update(status="assigned",candidate_owner_ids=owners,
                    disposition="existing_typed_shelf_preserved",evidence_role="supporting_context")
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
                    outline = dimensioned_source_outline(s['plan_source'], d) if s.get('plan_source') else None
                    surfaces.append({"id":s["id"],"material_role":"main_worktop","area_m2":round(l*w/1_000_000,6),
                        "polygon_mm":[[0,0],[l,0],[l,w],[0,w]],"coordinate_frame":"surface_local_mm",
                        'geometry_basis': 'dimensioned_blank_envelope',
                        **(outline or {}),
                        "dimensions":d,"observations":deepcopy(s["observations"])})
                row["worktop_outline"]={"area_basis":"gross_plan_outline","geometry_basis":VERSION,
                    "source_refs":[ident],"surfaces":surfaces,"kitchen_worktop":False}
        else:
            if len(measured) != MAX_SHELF_SURFACES:
                raise ValueError("Accepted shelf/light cannot be transferred: one physical surface is required")
            sizes=measured[0]
            if role=="led_strip_run":sizes={k:v for k,v in sizes.items() if k=="length"}
            else:
                for k in ("length","width"):sizes.setdefault(k,dimension(None,"unresolved",[ident]))
                sizes["thickness"]=thickness
            row=part(role,material="LED strip standard output" if role=="led_strip_run" else "visible shelf panel stock",**sizes)
            if role == 'fixed_open_shelf' and component['surfaces'][0].get('plan_source'):
                outline = dimensioned_source_outline(component['surfaces'][0]['plan_source'], sizes)
                if outline:
                    row['shelf_outline'] = outline
        if role in {'worktop', 'fixed_open_shelf'}:
            from use_cases.estimation_geometry_scale import corroborated_scale
            edges = []
            for surface in component['surfaces']:
                for observation in surface['observations']:
                    contour = observation['source'].get('source_contour')
                    if not contour or analyze['islands'].get(contour['view_id']) not in {'Front elevation','Rear view','Side view'}:
                        continue
                    view = views[contour['view_id']]
                    calibration = corroborated_scale(view, geometry['objects'][oid]['printed_dimensions'])
                    if not calibration or thickness.get('basis') in {'construction_assumption', 'unresolved'}:
                        continue
                    left, top, right, bottom = contour['bbox_px']
                    expected = thickness['mm']/calibration[0]
                    if right-left > bottom-top and abs((bottom-top)-expected) <= max(3., .08*expected):
                        edges.append(deepcopy(contour))
            if edges:
                row['source_elevation_edges'] = edges
        row.update(instance_ref=ident,inventory_item_id=target["id"] if target else ident,count_refs=[ident],
                   quantity_basis="one distinct source-observed component",source_component_binding=deepcopy(component),construction_policy=VERSION)
        if target is not None:
            scope_id=target["id"]
            removed=[p for p in target["parts"] if p["role"]=="shared_worktop"]
            cutouts = {c["id"]: deepcopy(c) for p in removed for c in p.get("worktop_cutouts", ())}
            if cutouts:
                row["worktop_cutouts"] = list(cutouts.values())
            if any(p.get("kitchen_worktop") for p in removed):
                row["kitchen_worktop"] = True
                if row.get("worktop_outline"):
                    row["worktop_outline"]["kitchen_worktop"] = True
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
    for oid, obj in parts["objects"].items():
        obj["source_component_audit"] = deepcopy(binding["audit"].get("objects", {}).get(oid, binding["audit"]))
