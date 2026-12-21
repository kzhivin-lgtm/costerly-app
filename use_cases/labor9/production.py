"""Scoped manufacturing evidence for the existing Parts, stock and operation engines."""
from collections import defaultdict
from use_cases import estimation_cb_geometry_parts as cb
from tools.estimation_understanding_contract import _object
from tools.estimation_worktop_geometry import bind_worktop_cutouts

LIMIT = 40
FINISH = ("wood_grain","solid_wood","plain","unclear")
ROLES = sorted(cb.VISIBLE_GRAIN_ROLES | {"fixed_open_shelf","shared_worktop","closure_exterior_skin"})
OTHER = ("wall_mount","sink","cooktop","cutout")
PROMPT = f"""
Return production (at most {LIMIT} distinct observations, [] if none).
Use the original view and an existing element ID. Box is [left,top,right,bottom] in 0..1000 of that view.
Identify exposed surfaces separately. Use the physical part role, finish wood_grain, plain, unclear or
solid_wood, and a common group string only for the same decor. Evidence is a brief visible cue.
A wood pattern is a clue only. Never infer solid timber from grain. For solid_wood provide the literal
printed source ID in source. Otherwise source and group may be empty strings.
For wall_mount identify only suspended casework with mounting evidence. For sink, cooktop or cutout
report only enclosed worktop openings on the clearest plan, one per physical opening, owned by its
worktop element. For these observations use finish unclear. Do not count appliances as parts.
Inspect all views for missed independent components, full exterior dimensions versus intermediate levels,
floor clearance, requirements, exposed returns, lighting runs and repeats before answering.
"""


def schema():
    text = {"type":"string"}
    return dict(type="array",items=_object(dict(element=text,view=text,
        box=dict(type="array",items={"type":"integer"}),role=dict(type="string",enum=ROLES+list(OTHER)),
        finish=dict(type="string",enum=list(FINISH)),group=text,evidence=text,source=text)))


def validate(rows,ids,views):
    from .lab import require, valid_region
    require(isinstance(rows,list) and len(rows)<=LIMIT,"production evidence limit")
    for x in rows:
        require(x["element"] in ids and x["view"] in views and x["role"] in ROLES+list(OTHER)
                and x["finish"] in FINISH and all(isinstance(x[k],str) for k in ("group","source","evidence")),
                "invalid production evidence")
        require(valid_region(x["box"]), "invalid observation box")


def _overlap(g,part,obs):
    field = g["fields"].get(part.get("field_id"))
    if not field or not field.get("placement") or field["evidence"]["view"]!=obs["view"]:
        return None
    frame = g["frames"][obs["view"]]
    x,y,r,s = [v*1000/frame[k] for v,k in zip(field["placement"],("width","height")*2)]
    a,b,c,d = obs["box"]
    return max(0,min(r,c)-max(x,a))*max(0,min(s,d)-max(y,b))/max(1,(r-x)*(s-y))


def attach(g,obj):
    from use_cases.estimation_cb_material_demand import _VENEER
    rows = g.get("attributes",{}).get("production",[])
    labels = {k:t for k,v,_,t in g["evidence"]["labels"]}
    labels.update({f"context.{i}":t for i,t in enumerate(g["evidence"].get("context",[])) if isinstance(t,str)})
    scopes = [*obj["blocks"],*obj["shared_parts"]]
    pending,matched = [],[]
    faces,cuts = defaultdict(list),defaultdict(list)
    parts = {p["part_id"]:p for b in scopes for p in b["parts"]}
    for p in parts.values():
        if p.get("material_note"):
            continue
        notes = [r for r in p.get("manufacturing_requirements",()) if r["kind"]=="finish"]
        if p["role"]!="cabinet_shelf" and not any(
                g.get("source_requirements",{}).get(r["id"],{}).get("selector")=="carcass"
                and p["role"] in r.get("roles",()) for r in notes):
            continue
        if len(notes)==1 and _VENEER.search(notes[0]["quote"]) and notes[0].get("scope_ids"):
            p["visual_stock"] = dict(surface="wood_grain",material=cb.VENEERED_MDF,
                                     refs=notes[0]["source_refs"],reason="Located printed finish.")
    for i,x in enumerate(rows):
        eid,vid,role=x["element"],x["view"],x["role"]
        owners=[b for b in scopes if eid in b["roots"] or eid in b.get("members",[])
                or any(p.get("element_id")==eid or p.get("feature_alias")==eid for p in b["parts"])]
        if g["elements"].get(eid,{}).get("scope") not in ("make","composite_source"):
            pending.append(i)
            continue
        if role=="wall_mount":
            eligible=[b for b in owners if b.get("construction") in
                      ("cabinet","kitchen","dresser","display_cabinet","sideboard","tv_unit","vanity")]
            if len(eligible)==1 and x["evidence"].strip():
                eligible[0].setdefault("wall_mount",dict(view_id=vid,evidence=x["evidence"],bbox_crop_1000=x["box"]))
                matched.append(i)
            else:
                pending.append(i)
            continue
        if role in OTHER:
            targets=[p for b in owners for p in b["parts"] if p.get("worktop_outline")]
            if len(targets)==1:
                cuts[targets[0]["part_id"]].append((i,dict(view_id=vid,bbox_px=x["box"],
                    fixture=role,surface="main_worktop")))
            else:
                pending.append(i)
            continue
        targets=[p for b in owners for p in b["parts"] if p["role"]==role]
        # One unlocated grain cue cannot change both side panels of a case.
        if (role=="carcass_side" and x["finish"]=="wood_grain" and not labels.get(x["source"])
                and any((p.get("quantity") or 0)>1 for p in targets)):
            pending.append(i)
            continue
        local=[(p,_overlap(g,p,x)) for p in targets]
        if any(n is not None for _,n in local):
            targets=[p for p,n in local if n is not None and n>=.55]
        elif len(targets)!=1:
            targets=[]
        if not targets:
            pending.append(i)
            continue
        cue=dict(view_id=vid,bbox_crop_1000=x["box"],finish=x["finish"],role=role,
                 finish_group=x["group"],evidence=x["evidence"])
        if cue["finish"]=="solid_wood":
            text=labels.get(x["source"],"")
            if cb.is_explicit_solid_wood_note(text):
                cue["solid_wood_note"]=dict(ref=x["source"],text=text)
            else:
                pending.append(i)
                continue
        for p in targets:
            faces[p["part_id"]].append((i,dict(cue,contour_ref=p.get("instance_ref") or p["part_id"])))
    for pid,entries in faces.items():
        p=parts[pid]
        evidence=[cue for _,cue in entries]
        if len({(cue["finish"],cue["finish_group"]) for cue in evidence})>1:
            pending.extend(i for i,_ in entries)
            p["finish_surfaces"]=evidence
            continue
        if p.get("material_note") or p["dimensions"].get("thickness",{}).get("source_text"):
            p["finish_surfaces"]=evidence
        else:
            cb.finish_visible_parts(dict(blocks=[dict(block_id=p["owner_id"],parts=[p])],shared_parts=[]),
                                    dict(finish_surfaces=evidence))
        matched.extend(i for i,_ in entries)
    for pid,entries in cuts.items():
        views={c["view_id"]:dict(width=1000,height=1000) for _,c in entries}
        holes=bind_worktop_cutouts([c for _,c in entries],views,g["view_roles"])
        if holes:
            parts[pid]["worktop_cutouts"]=holes
        target=matched if len(holes)==len(entries) else pending
        target.extend(i for i,_ in entries)
    return dict(observations=rows,matched=sorted(set(matched)-set(pending)),pending=sorted(set(pending)))
