"""Validation and single-object Understanding request contract."""
from pathlib import Path
import base64, hashlib, re
from use_cases.cycle_facts.registry import canonical_bytes, snapshot_digest, validate_scope
from tools.estimation_understanding_contract import _object
ROOT=Path(__file__).resolve().parent
MODEL='claude-sonnet-4-6'
# Physical type -> the existing routing vocabulary. Instances, even of the
# same type, have their own keys. A drawer front is not a second drawer box.
COMPONENTS = {
    "cabinet":"cabinet", "base_cabinet":"base", "upper_cabinet":"upper",
    "wardrobe":"wardrobe", "storage":"storage", "shelving":"shelving",
    "drawer_module":"drawers", "section":"section", "door":"door",
    "drawer_front":"fronts", "fixed_panel":"fixed", "side_panel":"side",
    "back_panel":"back", "partition":"partition", "wall_panel":"cladding",
    "shelf":"shelves", "pull_out_shelf":"pull_out_shelf", "rail":"hanging",
    "worktop":"worktop", "plinth":"plinth", "slab":"slab", "closure":"closure",
    "handle":"handle", "hardware":"hardware", "lighting":"lighting",
    "glass":"glass", "mirror":"mirror", "frame":"frame", "appliance":"equipment",
    "opening":"opening", "finish":"finish", "other":"other",
}
AXES = ("width", "height", "depth", "thickness", "other")
PURPOSES = ("overall", "section", "part", "clearance", "position", "level", "other")


def dimension_role(axis, purpose):
    require(axis in AXES and purpose in PURPOSES, "invalid dimension type")
    return axis if purpose=="overall" else f"{purpose} {axis}"


def _identify(raw, evidence=None):
    """Translate answer-local aliases together, before validating any cross-reference."""
    if not any("ref" in el for el in raw["elements"]):
        return raw  # Already normalized or a persisted historical answer.
    keys = dict.fromkeys(el["ref"] for el in raw["elements"] if el["ref"] not in ("","?"))
    ids = {key:f"E{i}" for i,key in enumerate(keys,1)}
    def owner(key):
        return ids.get(key, "?")
    # Preserve the original caption as evidence. Existing readers of the
    # operational name must see only the physical type, never prose which
    # might mention a neighbour, a host or an appliance in a negative clause.
    elements = [dict({k:v for k,v in el.items() if k!="ref"}, id=owner(el["ref"]),
                     source_name=el["name"], name=el["kind"],
                     parent=owner(el["parent"]) if el["parent"] else "", typed=True)
                for el in raw["elements"]]
    out = dict(raw,elements=elements)
    values={r[0]:r[3] for r in (evidence or {}).get("readings",())}
    for group in ("requirements","production","measurements"):
        if group not in raw:
            continue
        rows=[]
        for row in raw[group]:
            ref=row["element"]
            if group=="measurements" and ref not in ids:
                # A group of equal printed widths can address multiple separate
                # bays. Do not distribute unequal readings by arbitrary order.
                targets=re.split(r"\s*[,/]\s*",ref)
                mids=row["ids"]
                sizes={values.get(m) for m in mids}
                if (len(targets)>1 and len(set(targets))==len(targets)==len(mids)
                        and len(set(mids))==len(mids) and all(k in ids for k in targets)
                        and len(sizes)==1 and None not in sizes):
                    rows.extend(dict(row,element=ids[k],ids=[m]) for k,m in zip(targets,mids))
                    continue
            rows.append(dict(row,element=owner(ref)))
        out[group]=rows
    for row in out["measurements"]:
        row["role"] = dimension_role(row["axis"],row["purpose"])
    return out
def require(ok,message):
    if not ok: raise ValueError(message)
def digest(data):return hashlib.sha256(data).hexdigest()
def coords(b):return [b[k] for k in ('top_left_x','top_left_y','bottom_right_x','bottom_right_y')]
def schema():
    from . import production
    text={'type':'string'}
    arr=lambda typ:{'type':'array','items':typ}
    choice=lambda s:dict(type='string',enum=s.split())
    region=_object(dict(view=text,box=arr({'type':'integer'})))
    return _object(dict(product=text,category=text,brief=text,
        views=arr(_object(dict(view=text,projection=text,content=choice("Interior Exterior Context Unknown Detail")))),
        elements=arr(_object(dict(ref=text,name=text,kind=choice(" ".join(COMPONENTS)),parent=text,scope=choice('make host context excluded uncertain'),
                         quantity={"type":"integer"},front_refs=arr({"type":"integer"}),material=text,
                         evidence=text,regions=arr(region)))),
        measurements=arr(_object(dict(ids=arr(text),element=text,axis=choice(" ".join(AXES)),
                               purpose=choice(" ".join(PURPOSES)),
                               status=choice('usable context rejected unresolved'),basis=text))),
        requirements=arr(_object(dict(element=text,requirement=text,evidence=text))),
        production=production.schema(),uncertainties=arr(text)))
def request(package,origin):
    require(snapshot_digest(package)==origin['package_sha256'],'package changed')
    data=package['evidence']
    ids=[v['view'] for v in data['views']]
    require(data['item']==origin['object'] and set(ids)==set(origin['crop_frames']),'scope mismatch')
    require([m['view']for m in package['media']]==ids and len(ids)==len(set(ids)),'media mismatch')
    require(all(set(m[1])<=set(ids) for m in data['readings']) and all(x[1] in ids for x in data['labels']),'off-scope text')
    content=[dict(type='text',text=canonical_bytes(data).decode())]
    for m in package['media']:
        require(digest(base64.b64decode(m['png'],validate=True))==m['sha256'],'media changed')
        content.extend([dict(type='text',text=m['view']),dict(type='image',source={'type':'base64','media_type':'image/png','data':m['png']})])
    return dict(model=MODEL,max_tokens=6000,thinking={'type':'disabled'},system=(ROOT/'understanding.txt').read_text(),
                output_config={'effort':'medium','format':{'type':'json_schema','schema':schema()}},
                messages=[dict(role='user',content=content)])
def _assignments(rows, evidence, owners, held):
    """The source owns the inventory. Only coalesce agreeing assignments."""
    issued = {r[0]: [] for r in evidence["readings"]}
    require(len(issued) == len(evidence["readings"]), "duplicate source ID")
    for row in rows:
        ids = [row["id"]] if "id" in row else row["ids"]
        if not ids:
            held.append("Empty measurement reference")
        for mid in ids:
            if mid not in issued:
                held.append(f"Unknown measurement reference {mid}")
                continue
            issued[mid].append(dict(id=mid, **{k:row[k] for k in ("element","role","status","basis","axis","purpose") if k in row}))
    for mid, matches in issued.items():
        valid = {r["element"] for r in matches}
        primary = [r for r in matches if r["status"] != "duplicate"] or matches
        orphan = any("axis" in r and r["status"]=="usable" and r["element"] not in owners
                     for r in primary)
        if (not orphan and len(valid) == 1 and valid <= owners | {"?"}
                and len({(r["status"], r["role"]) for r in primary}) == 1):
            yield min(primary, key=lambda r:r["basis"])
            continue
        reason = ("no measurement assignment returned" if not matches else
                  "conflicting assignments" if len(matches)>1 else "unknown measurement owner")
        if matches:
            held.append(f"{mid}: {reason}")
        if orphan and len(matches)==1:
            yield dict(primary[0],element="?",status="unresolved",basis=reason)
        else:
            yield dict(id=mid,element="?",role="unassigned",status="unresolved",basis=reason)


def expand(result, evidence):
    """Normalize local mistakes before enforcing strict source and scope invariants."""
    from . import production
    result = _identify(result,evidence)
    views = {v["view"] for v in evidence["views"]}
    withheld = []
    projections = {}
    for row in result["views"]:
        v = row["view"]
        if v not in views:
            withheld.append(f"Unknown view {v}")
        elif v in projections and projections[v] != row:
            projections[v] = None
        else:
            projections[v] = row
    require(projections or not views, "projection coverage")
    ordered = []
    for v in (row["view"] for row in evidence["views"]):
        if not projections.get(v):
            withheld.append(f"Unassigned projection {v}")
        ordered.append(projections.get(v) or dict(view=v, projection="Unknown", content="Unknown"))
    inventory = {}
    disputed = set()
    for el in result["elements"]:
        eid = el["id"]
        if not eid or eid=="?":
            withheld.append("Unidentified element")
        elif eid in inventory and inventory[eid] != el:
            disputed.add(eid)
            inventory[eid] = dict(id=eid, parent="?", name="Ambiguous component", kind="unknown",
                                  evidence="conflicting element definitions", regions=[],scope="uncertain")
            withheld.append(f"Conflicting definitions of element {eid}")
        else:
            inventory[eid] = el
    parents = {eid:el.get("parent") for eid,el in inventory.items()}
    owners = inventory.keys() - disputed
    readings = list(_assignments(result["measurements"], evidence, owners, withheld))
    requirements = []
    for row in result["requirements"]:
        if row["element"] not in owners | {"?"}:
            withheld.append(f"Unknown requirement owner {row['element']}")
            row = dict(row,element="?")
        requirements.append(row)
    elements = []
    for el in inventory.values():
        seen, key = set(), el["id"]
        while key in parents and key not in seen:
            seen.add(key)
            key=parents[key]
        if key in seen or (el.get("parent") and el["parent"] not in parents):
            el=dict(el,parent="?")
        regions = []
        for index, region in enumerate(el["regions"]):
            if region["view"] in views and valid_region(region["box"]):
                regions.append(region)
            else:
                withheld.append(f"Rejected region {index} of {el['id']} (invalid view or box)")
        elements.append(dict(el, regions=regions))
    expanded = dict(result,measurements=readings,elements=elements,views=ordered,requirements=requirements)
    if "production" in result:
        accepted = []
        for index, obs in enumerate(result["production"]):
            try:
                production.validate([obs], owners, views)
            except ValueError as exc:
                withheld.append(f"Rejected production observation {index} ({exc})")
            else:
                accepted.append(obs)
        expanded["production"] = accepted
    if withheld:
        expanded["uncertainties"] = [*result.get("uncertainties", []), *withheld]
    validate(expanded, evidence)
    from .drawing_evidence import scheduled_sections
    return scheduled_sections(expanded, evidence)


def valid_region(box):
    return (isinstance(box, list) and len(box) == 4 and all(type(n) is int for n in box)
            and 0 <= box[0] < box[2] <= 1000 and 0 <= box[1] < box[3] <= 1000)


def validate(result,e):
    ids=[x['id']for x in result['elements']]
    views=[v['view']for v in e['views']]
    require(len(ids)==len(set(ids)) and ids and '?' not in ids,'element IDs')
    require(sorted(x['view']for x in result['views'])==sorted(views),'projection coverage')
    require(sorted(x['id']for x in result['measurements'])==sorted(m[0]for m in e['readings']),'measurement coverage')
    from . import production
    production.validate(result.get('production',[]),ids,views)
    for x in result['measurements']+result['requirements']:
        require(x['element'] in ids+['?'],'unknown owner')
    for el in result['elements']:
        for r in el['regions']:
            require(r['view'] in views and valid_region(r['box']),'invalid region')
