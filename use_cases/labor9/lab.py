"""Validation and single-object Understanding request contract."""
from pathlib import Path
import base64, hashlib
from use_cases.cycle_facts.registry import canonical_bytes, snapshot_digest, validate_scope
from tools.estimation_understanding_contract import _object
ROOT=Path(__file__).resolve().parent
MODEL='claude-sonnet-4-6'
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
        elements=arr(_object(dict(id=text,name=text,kind=text,parent=text,scope=choice('make host context excluded uncertain'),
                         evidence=text,regions=arr(region)))),
        measurements=arr(_object(dict(ids=arr(text),element=text,role=text,
                               status=choice('usable context duplicate rejected unresolved'),basis=text))),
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
def expand(result, evidence):
    """Restore one row per source ID. Never broadcast a numeric value or merge witnesses."""
    readings = []
    for row in result["measurements"]:
        if "id" in row:  # Archived response
            readings.append(row)
            continue
        ids = row["ids"]
        require(isinstance(ids,list) and ids and all(isinstance(i,str) for i in ids),"measurement IDs")
        readings.extend(dict(id=i,element=row["element"],role=row["role"],
                             status=row["status"],basis=row["basis"]) for i in ids)
    # The inventory belongs to the source, not to the model. A missing
    # assignment cannot authorize a value. Foreign and duplicate IDs still fail.
    seen = {r["id"] for r in readings}
    readings.extend(dict(id=i, element="?", role="unassigned", status="unresolved",
                         basis="no measurement assignment returned")
                    for i,*_ in evidence["readings"] if i not in seen)
    # Optional observations can be rejected in isolation. Never clamp a box,
    # move a source to another view or remove an element from the inventory.
    from . import production
    views = {v["view"] for v in evidence["views"]}
    withheld = []
    # Parent links are hints. A missing, foreign or circular hint must
    # never convey ownership to a different front or cancel valid readings.
    parents = {e["id"]:e.get("parent") for e in result["elements"]}
    elements = []
    for el in result["elements"]:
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
    expanded = dict(result,measurements=readings,elements=elements)
    if "production" in result:
        accepted = []
        for index, obs in enumerate(result["production"]):
            try:
                production.validate([obs], parents, views)
            except ValueError as exc:
                withheld.append(f"Rejected production observation {index} ({exc})")
            else:
                accepted.append(obs)
        expanded["production"] = accepted
    if withheld:
        expanded["uncertainties"] = [*result.get("uncertainties", []), *withheld]
    validate(expanded, evidence)
    return expanded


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
