"""Resolve item-local dimensions from captions and measured, aligned drawing views.
The model proposes roles. A printed value, a physical owner and a view witness
are independent. No view proposal supplies a measurement by itself.
"""
from collections import defaultdict
import re
from itertools import pairwise
import io,base64
from PIL import Image
import numpy as np
from .casework_resolution import centre,only
from .element_resolution import overlap,validate,verified_bindings,FUNCTIONS,SUBORDINATE
from .concepts import BODY,DRAWER
from .surface_geometry import intervals,rect
from . import tick_dimensions as ticks
from . import front_evidence as faces
from .lab import require

AXES={
 'width':r'width|ширин\w*|רוחב|w|ш',
 'height':r'height|высот\w*|גובה|h|в',
 'depth':r'depth|глубин\w*|עומק|d|г'}
UNIT=r'cm|mm|см|мм|ס["״”]?מ|מ["״”]?מ'
AXIS='|'.join(AXES.values())
NUMBER=r'\d+(?:[.,]\d+)?'
FIELD=re.compile(r'(?<![^\W\d_])(?P<axis>'+AXIS+r')\s*[:=]?\s*(?P<n>'+NUMBER+r')\s*(?P<u>'+UNIT+r')?',re.I)

def mm(number,unit):
    return float(number.replace(',','.'))*(10 if unit.lower().startswith(('с','c','ס')) else 1)

def schedule_axes(text):
    from use_cases.estimation_casework_notes import read_envelope
    return read_envelope([dict(kind="dimension",polarity="required",roles=["carcass_side"],
                               quote=text,source_ref="sheet")])


def specifications(text, parsed=None):
    """Never infer axis order for an unlabeled tuple or units from the PDF default."""
    if ";" in text or "\n" in text:
        result = parsed if parsed is not None else schedule_axes(text)
        if result["conflicts"]:
            return {}
        if len(result["axes"]) == 3:
            return {k:r["mm"] for k,r in result["axes"].items()}
    original=text
    text=re.sub(r'(?<=\d)\s*[xх×*]\s*(?=[^\W\d_])',' ',text,flags=re.I)
    fields=list(FIELD.finditer(text))
    if len(fields)<3:
        # Fall back to the established multilingual axis lexicon. It still
        # requires three distinct named axes and one explicit unit.
        from use_cases.estimation_casework_notes import envelope_notes
        triple=envelope_notes([dict(kind='dimension',polarity='required',roles=['carcass_side'],
                                    quote=original,source_ref='sheet')])
        return {axis:d['mm'] for axis,d in triple.items()}
    if len(fields)!=3:return {}
    if any(re.search(r'[^\s,;:/xх×*|]',text[a.end():b.start()],re.I) for a,b in pairwise(fields)):return {}
    units={m['u'].lower() for m in fields if m['u']}
    if not units or (len(units)>1 and any(not m['u'] for m in fields)):return {}
    out={}
    for m in fields:
        axis=only(k for k,rx in AXES.items() if re.fullmatch(rx,m['axis'],re.I))
        if not axis or axis in out:return {}
        out[axis]=mm(m['n'],m['u'] or next(iter(units)))
    return out if min(out.values())>0 else {}

def signed_schedule(notes):
    """Read the scoped sheet notes once per pass, with one source list per physical axis."""
    candidates = defaultdict(lambda: defaultdict(list))
    local = defaultdict(lambda: defaultdict(list))
    for i, text in enumerate(notes):
        if not re.search(BODY, text, re.I):
            continue
        parsed = schedule_axes(text)
        if parsed["conflicts"]:
            return {}
        values = specifications(text, parsed)
        if not values:
            continue
        ref = f"sheet.{i}"
        for axis, value in values.items():
            candidates[axis][value].append(ref)
        for axis, lengths in parsed["local_axes"].items():
            for value in lengths:
                local[axis][value].append(ref)
    if len(candidates) != 3 or any(len(group) != 1 for group in candidates.values()):
        return {}
    whole = {axis: next(iter(values.items())) for axis, values in candidates.items()}
    if not local:
        return {"whole": whole}
    # A partial return is not a second full-width unit. Only disjoint, named
    # sections whose dimensions close the total can inherit the common height.
    if set(local) != {"main", "return", "return_span"} or any(len(v) != 1 for v in local.values()):
        return {}
    main, side, span = (next(iter(local[k].items())) for k in ("main", "return", "return_span"))
    if main[0] + side[0] != whole["width"][0]:
        return {}
    return {"main": dict(whole, width=main), "return": dict(whole, width=span, depth=side)}



def scheduled_sections(result, evidence):
    """Use the same schedule for two bodies whether returned separately or under one item."""
    elements = result["elements"]
    nested = [e for e in elements if e.get("typed") and e["kind"]=="section" and e["scope"]=="make"]
    if len(nested)!=2 or not nested[0]["parent"] or nested[0]["parent"]!=nested[1]["parent"]:
        return result
    parent = nested[0]["parent"]
    roots = [e for e in elements if e["scope"]=="make" and not e["parent"]]
    if len(roots)!=1 or roots[0]["id"]!=parent or roots[0]["kind"] not in ("cabinet","wardrobe","storage","shelving"):
        return result
    children = {e["id"] for e in nested}
    # A continuous base or a clearance belongs to the whole. Keep its evidence
    # there once without using it to decide how many cabinets the plan contains.
    if any(e["scope"]=="make" and e["parent"]==parent and e["id"] not in children
           and e["kind"] not in ("plinth","opening") for e in elements):
        return result
    schedule = signed_schedule(evidence.get("sheet_text", ()))
    if "return" not in schedule:
        return result
    # Width on the front elevation of a return is its local depth. Retain
    # the whole as a source record so it cannot generate a third body.
    main = schedule["main"]["width"][0]
    side = schedule["return"]["depth"][0]
    values = {row[0]:row[3] for row in evidence["readings"]}
    widths = {k:{values[m["id"]] for m in result["measurements"]
                 if m["element"]==k and m["status"]=="usable" and m.get("axis")=="width"
                 and m.get("purpose") in ("overall","section")} for k in children}
    # A return is measured across the whole and again along its own open
    # face. Both widths may be present. Preserve both for section_sizes.
    span = schedule["return"]["width"][0]
    if (main==side or {main} not in widths.values()
            or not any(side in w and w <= {side,span} for w in widths.values())):
        return result
    return dict(result, elements=[
        dict(e,scope="context") if e["id"]==parent else
        dict(e,parent="",kind="cabinet",name="cabinet") if e["id"] in children else e
        for e in elements])

def usable(row):
    return not row['hold'] and not row['possible_same_as'] and row['scope'] in ('make','review')

class Evidence:
    def __init__(self,pack,raw,z):
        self.z=z;self.e=z['effective'];self.ev=pack['evidence']
        self.excluded=[q for q in raw['elements'] if q['scope']=='excluded']
        self.elements={q['id']:q for q in raw['elements'] if q['scope']=='make'}
        self.records=z['element_decisions'];self.ledger=z['measurements']
        self.read={q[0]:q for q in self.ev['readings']}
        self.proposals={q['id']:q for q in raw['measurements']}
        self.media={m['view']:m['png'] for m in pack['media']}
        self.images={}
        self.grays={}
        self.labels={k:(v,b,t) for k,v,b,t in self.ev['labels']}
        self.facts=dict(axes=[],bands=[],registrations=[],choices={},components={})
        self.ids=self.e['elements']

    def gray(self,v):
        if v not in self.grays:
            with Image.open(io.BytesIO(base64.b64decode(self.media[v]))) as image:
                self.grays[v]=np.asarray(image.convert('L'))
        return self.grays[v]

    def canonical(self,k):
        return self.ledger[k].get('source',k) if self.ledger[k]['status']=='duplicate' else k

    def promote(self,eid,role,parent=None):
        if not eid or not usable(self.records[eid]):return False
        if role in self.ids and self.ids[role]!=eid:return False
        if parent and (parent not in self.ids or self.ids[parent]==eid):return False
        if "assembly" in self.z:
            from . import assembly_scope
            claim = self.z["assembly"]["proposals"].get(eid)
            if not claim or claim["held"] or claim["original"]!="make":return False
            claim["key"]=role
            assembly_scope.promote(self.z,eid,"signed_schedule")
        for old in list(self.ids):
            if self.ids[old]==eid and old!=role:
                if any(d['owner']==old for d in self.e['dimensions'].values()):return False
                # A schedule may qualify a section (e.g. shelving -> case).
                # Rename both sides of existing edges together.
                self.e['parents'] = {(role if k==old else k):(role if v==old else v)
                                     for k,v in self.e['parents'].items()}
                del self.ids[old]
        self.ids[role]=eid
        self.z['source_scope'][eid]='make'
        row=self.records[eid]
        row.update(scope='make',existence='confirmed',purpose='confirmed')
        row['evidence']['registered']=role
        self.e['observed_elements'][eid]=dict(role=role,scope='make',identity='distinct_candidate')
        if parent:self.e['parents'][role]=parent
        return True

    def bind(self,role,axis,value,refs,method,*,scope=None):
        key=role+'.'+axis
        if not value or value<=0 or not refs or key in self.e['dimensions']:return False
        readings=list(dict.fromkeys(self.canonical(k) for k in refs if k in self.read))
        if method == "signed_axes":
            # A superseded OCR number cannot veto its independent written source.
            readings = [k for k in readings if self.read[k][3] == value and self.ledger[k]["status"] == "unresolved"]
        if any(self.read[k][3]!=value or self.ledger[k]['status']!='unresolved' for k in readings):return False
        extra=[k for k in refs if k not in self.read]
        if not readings and not any(k.startswith('sheet.') for k in extra):return False
        self.e['dimensions'][key]=dict(owner=role,role=axis,mm=value,refs=readings+extra,
                                        evidence_method=method)
        if scope:
            self.e['dimensions'][key]['schedule_scope'] = scope
        for k in readings:
            self.ledger[k]=dict(status='confirmed',owner=role,role=axis,mm=value,
                                view=self.read[k][1][0],basis=method)
        return True

    def choice(self,key,working,unit,refs,basis,**details):
        self.facts['choices'][key]=dict(working=working,unit=unit,refs=refs,basis=basis,details=details)

    def box(self,eid,v):
        return only(q['box'] for q in self.elements[eid]['regions'] if q['view']==v)

    def matches(self,v,rx,lo=0,hi=1000):
        return [(k,b) for k,(w,b,t) in self.labels.items()
                if w==v and lo<=centre(b)[0]<=hi and re.search(rx,t,re.I)]

    def reconcile(self):
        # An overlapping OCR copy with the wrong proposed axis must not veto
        # two independent printed spans. Retain the rejected interpretation.
        for k,m in self.proposals.items():
            if m['status']!='duplicate' or self.ledger[k]['status']!='unresolved':continue
            _,vs,_,value,box,_=self.read[k]
            peers=[j for j,(_,views,_,n,b,_) in self.read.items()
                   if j!=k and views==vs and n==value and value and overlap(box,b)>.5 and self.proposals[j]['element']==m['element']
                   and self.proposals[j]['status']=='usable' and self.ledger[j]['status']=='unresolved']
            if len(peers)==1:
                self.ledger[k]=dict(status='duplicate',source=peers[0],basis='overlap_equal_literal')

        from .dimension_repeats import flatten_aliases
        flatten_aliases(self.ledger,{k:(tuple(vs),n) for k,vs,_,n,_,_ in self.ev['readings']})

    def direct_assignments(self):
        """Keep independent bodies and their dimensions, including incomplete ones."""
        for eid,row in self.records.items():
            el=self.elements[eid]
            if el.get("typed"):
                if row["scope"]!="make" or eid not in self.ids.values():continue
            elif (row["scope"] not in ("make","review") or row["hold"] or el.get("parent")
                    or row["family"] not in ("cabinet","storage","shelving") or
                    not row["evidence"].get("direct_scope")):
                continue
            role=next((k for k,v in self.ids.items() if v==eid),None)
            if not role:
                if row["possible_same_as"]:
                    # A run can contain unmeasured subregions on several views.
                    # Retain those regions as pending, never as additional units.
                    regions={r["view"]:r["box"] for r in el["regions"]}
                    def inside(peer):
                        boxes=self.elements[peer]["regions"]
                        return (not self.records[peer]["declared"] and peer not in self.ids.values()
                                and len({r["view"] for r in boxes})>1
                                and all((outer:=regions.get(r["view"])) and outer!=r["box"] and
                                    all(outer[i]<=r["box"][i]<r["box"][i+2]<=outer[i+2] for i in (0,1))
                                    for r in boxes))
                    if not row["declared"] or not all(inside(peer) for peer in row["possible_same_as"]):
                        continue
                    row["evidence"]["contained_regions"]=row["possible_same_as"]
                    for peer in row["possible_same_as"]:
                        self.records[peer]["possible_same_as"].remove(eid)
                        self.records[peer]["evidence"]["included_in"]=eid
                    row["possible_same_as"]=[]
                if row["evidence"].get("included_in"):continue
                role=row["family"]+"."+eid
                if not self.promote(eid,role):continue
            if row["possible_same_as"]:continue
            for axis,total in row["evidence"].get("section_totals",{}).items():
                key=role+"."+axis
                if key in self.e["dimensions"] or any(s["axis"]==axis for s in row["declared"]):continue
                self.e.setdefault("derived",{})[key]=dict(total,owner=role,role=axis,method="section_chain")
                row["evidence"]["assigned_axis"]=True
            for size in row["declared"]:
                axis=size["axis"]
                if role+"."+axis in self.e["dimensions"]:continue
                if size["status"]=="conflicting":
                    for mid in size["refs"]:
                        if self.ledger[mid]["status"]=="unresolved":
                            self.ledger[mid]=dict(status="conflicting",reason=role+"."+axis)
                    continue
                refs=[k for k in size["refs"] if self.ledger[self.canonical(k)]["status"]=="unresolved"
                      and self.read[self.canonical(k)][3]==size["mm"]]
                if refs and self.bind(role,axis,size["mm"],refs,"assigned_axis"):
                    row["evidence"]["assigned_axis"]=True

    def keep_supported(self):
        """Preserve named physical scope even where no scale can be established."""
        notes=' '.join(self.ev['sheet_text'])
        for eid,row in self.records.items():
            if row['scope']!='review' or not usable(row) or row['purpose']!='confirmed':continue
            role=row['family'];proof=row['evidence']
            if role=='storage' and proof.get('storage_columns') and re.search(BODY,notes,re.I):
                if not self.promote(eid,role):continue
                for j in proof['storage_columns']:
                    sub=self.records[j]
                    if sub['scope']=='review' and sub['purpose']=='confirmed':
                        self.promote(j,sub['family']+'.'+j,role)
            elif role in ('shelving','cabinet') and proof['captions'] and (
                   proof['outlines'] or row['declared']) and re.search(FUNCTIONS[role],notes,re.I):
                if re.search(FUNCTIONS['cold_storage_zone'],self.elements[eid]['name'],re.I):continue
                self.promote(eid,role+'.'+eid)

    def captioned_casework(self):
        """Recover isolated casework only from a scoped caption AND independent spans."""
        from use_cases.estimation_casework_notes import niche_dimensions
        if self.ids or self.e['dimensions']:return
        notes=self.ev['sheet_text']
        niche=r'\b(?:ниша|niche|נישה)\b'
        chest=r'комод|chest of drawers|dresser|שידת מגירות'
        owners=[k for k,row in self.records.items() if row['family'] in ('shelving','cabinet')
                and not row['possible_same_as'] and row['hold'] in (None,'door motion unsupported')
                and row['scope']=='review']
        eid=only(owners)
        if not eid:return
        proposal=self.elements[eid]
        title=proposal['name']+' '+proposal['kind']
        spans={}
        for axis in ('width','height'):
            span=only(k for k,m in self.proposals.items() if m['element']==eid and m['status']=='usable'
                      and re.search('|'.join(AXES[axis].split('|')[:-2]),m['role'],re.I)
                      and re.search(r'overall|total|niche|габарит|общ\w*|ниш|כולל|נישה',m['role'],re.I)
                      and self.read[k][3] and self.ledger[k]['status']=='unresolved')
            if not span:return
            spans[axis]=span
        w,h=spans.values()
        view=only(self.read[w][1])
        if not view or self.read[h][1]!=[view] or not self.box(eid,view):return
        if re.search(niche,title,re.I):
            captions=[dict(quote=t,source_ref='sheet.'+str(i),kind='dimension',polarity='required',
                           roles=['cabinet_shelf','door_front']) for i,t in enumerate(notes)
                      if re.search(niche,t,re.I) and re.search(r'двер|door|דלת',t,re.I)]
            from .source_requirements import NEG, UNCERTAIN, ALT
            if len(captions)!=1 or re.search(NEG+'|'+UNCERTAIN+'|'+ALT,captions[0]['quote'],re.I):return
            sizes=niche_dimensions(captions+[dict(kind='dimension',polarity='required',source_ref=k,
                    quote=self.read[k][2],roles=['door_front'],value=a) for a,k in spans.items()])
            if not sizes or sizes[:2]!=(self.read[w][3],self.read[h][3]):return
            # The missing axis is inferred by elimination, not a labelled depth.
            self.records[eid]['hold']=None
            if not self.promote(eid,'cabinet'):return
            self.choice('cabinet.depth',sizes[2],'mm',sizes[3],'remaining_caption_axis',owner='cabinet',recipe='shelved_niche',refs_for_parts=sizes[3],shelves=sizes[4])
            self.choice('cabinet.opening','unknown','choice',sizes[3],'door_motion_not_specified')
            role='cabinet'
        elif (re.search(chest,title,re.I) and sum(bool(re.search(chest,t,re.I)) for t in notes)==1
              and self.z['roles'][view]=='elevation' and any(q['view']==view for q in
                  self.records[eid]['evidence']['outlines']) and self.promote(eid,'dresser')):
            role='dresser'
        else:return
        for axis,k in spans.items():
            self.bind(role,axis,self.read[k][3],[k],'caption_and_spans')
        if role=='dresser':self.drawer_grid(eid,view,w,h)

    def drawer_grid(self,eid,v,w,h):
        """Require a closed grid with a distinct, aligned printed height per row."""
        from types import SimpleNamespace
        from use_cases.cycle_facts.raster_contours import raster_candidates
        with Image.open(io.BytesIO(base64.b64decode(self.media[v]))) as im:
            if im.width*im.height>5_000_000:return
            pix=SimpleNamespace(width=im.width,height=im.height,n=3,samples_mv=im.convert('RGB').tobytes())
        body=self.box(eid,v)
        cells=[c['bbox'] for c in raster_candidates(pix) if
               overlap([x*1000/s for x,s in zip(c['bbox'],[pix.width,pix.height]*2)],body)>.93]
        if not 2<=len(cells)<=80:return
        heights=[]
        for k,q in self.proposals.items():
            if q['status']!='usable' or q['element'] not in self.elements or self.read[k][1]!=[v]:continue
            if q['element']==eid:continue
            el=self.elements[q['element']]
            if not re.search(DRAWER,el['kind']+' '+el['name'],re.I):continue
            if not re.search(r'height|высот|גובה',q['role'],re.I):continue
            x,y=centre(self.read[k][4])
            if body[0]<x<body[2] or not self.read[k][3]:continue
            if self.ledger[k]['status']!='unresolved' and self.ledger[k].get('role')!='datum':return
            row=sorted(c for c in cells if c[1]<=y*pix.height/1000<c[3])
            if not row or any(b[0]<a[2]-2 for a,b in pairwise(row)):return
            heights.append((y,k,row))
        heights.sort()
        if len(heights)<2 or sorted(c for _,_,row in heights for c in row)!=sorted(cells):return
        if not .85<=sum(self.read[k][3] for _,k,_ in heights)/self.read[h][3]<=1:return
        scale=(max(c[2] for c in cells)-min(c[0] for c in cells))/self.read[w][3]
        if not all(.85<=(c[3]-c[1])/self.read[k][3]/scale<=1.15 for _,k,row in heights for c in row):return
        registered=[]
        for i,(_,k,row) in enumerate(heights,1):
            key=f'dresser.row.{i}.height'
            self.ledger[k]=dict(status='unresolved')
            self.bind('dresser',f'row.{i}.height',self.read[k][3],[k],'aligned_closed_drawer_row')
            registered.extend(dict(view=v,box=c,unit='package_pixels',motion='drawer',height_ref=key,
                                   status='inferred',row=i,column=j) for j,c in enumerate(row,1))
        self.facts.setdefault('cells',{})['dresser']=registered
        self.choice('dresser.count',len(cells),'count',[w,h]+[k for _,k,_ in heights],
                    'aligned_closed_drawer_rows',view=v,not_hardware=True)

    def section_sizes(self, owners, schedule):
        """Identify the two physical owners. A repeated number is optional evidence."""
        def votes(eid):
            element = self.elements[eid]
            if element.get("typed"):return set()
            text = " ".join((element.get("kind", ""), element.get("name", ""))).replace("_", " ")
            roles = set()
            if re.search(r"\bmain\b|основн\w*|ראשי", text, re.I):
                roles.add("main")
            if re.search(r"\b(?:return|side)\b|боков\w*|торцев\w*|יחידת צד", text, re.I):
                roles.add("return")
            return roles

        names = {k: votes(k) for k in owners}
        if any(len(v) > 1 for v in names.values()):
            return
        pairs = [(a, b) for a, b in (owners, owners[::-1])
                 if "return" not in names[a] and "main" not in names[b]]
        if len(pairs) > 1:
            # A return can be identified by its footprint even if the main
            # width is missing from OCR. The adjacent cabinet may have the
            # same depth as the return's width, so the measured axis matters.
            def support(eid, part, axis, *, width=False):
                return any(q["element"] == eid and q["status"] in ("duplicate", "usable")
                           and self.read[k][3] == schedule[part][axis][0]
                           and (not width or re.search(r"\b(?:" + AXES["width"] + r")\b", q["role"], re.I))
                           for k, q in self.proposals.items())
            main = only(k for k in owners if support(k, "main", "width", width=True))
            side = only(k for k in owners if support(k, "return", "width", width=True)
                        and support(k, "return", "depth"))
            if main or side:
                pairs = [(a, b) for a, b in pairs if (not main or a == main) and (not side or b == side)]
            else:
                pairs = [(a, b) for a, b in pairs if support(a, "main", "width")
                         and support(b, "return", "depth") and support(b, "return", "width")]
        if len(pairs) != 1:
            return
        main, side = pairs[0]
        return [(main, "cabinet", "main"), (side, "cabinet." + side, "return")]

    def section_children(self, sections):
        """Keep an explicitly nested shelf bank with its one matching section."""
        bodies = {k:role for k,role,_ in sections if self.ids.get(role)==k}
        if len(bodies)!=len(sections):
            return
        for role,k in self.ids.items():
            child = self.elements.get(k, {})
            parent = child.get("parent")
            if (role.split(".")[0] not in ("shelving","shelves") or parent not in bodies or not usable(self.records[k])
                    or role in self.e["parents"] or any(d["owner"]==role for d in self.e["dimensions"].values())):
                continue
            matches = {eid for eid in bodies for r in self.elements[eid].get("regions", ())
                       for c in child.get("regions", ())
                       if r["view"]==c["view"] and overlap(r["box"],c["box"])>=.95}
            if matches=={parent} and bodies[parent] not in self.e["parents"]:
                self.e["parents"][role] = bodies[parent]

    def schedule(self, *, sections_only=False):
        schedule = signed_schedule(self.ev["sheet_text"])
        if not schedule:
            return
        def body(k,row):
            if self.elements[k].get("typed"):
                return (not self.elements[k]["parent"] and row["scope"]=="make"
                        and row["family"] in ("storage","cabinet","wardrobe","base","upper","shelving"))
            return (not (self.elements[k].get("parent") in self.elements and
                           (row["evidence"].get("registered") or "").split(".")[0]
                           in SUBORDINATE)
                  and row["family"] in ("storage", "cabinet") and row["evidence"]["outlines"]
                  and re.search(BODY, self.elements[k]["kind"] + " " + self.elements[k].get("name", ""), re.I))
        owners = [k for k,row in self.records.items() if k in self.elements and usable(row) and body(k,row)]
        if "whole" not in schedule:
            sections = self.section_sizes(owners, schedule) if len(owners) == 2 else None
            if not sections:
                return
            # Check both roles before promoting either. Keep any other registered owner.
            for eid, role, scope in sections:
                claim = self.z.get("assembly", {}).get("proposals", {}).get(eid)
                if (self.ids.get(role, eid) != eid or
                        ("assembly" in self.z and (not claim or claim["held"] or claim["original"] != "make"))):
                    return
            for eid, role, scope in sections:
                if not self.promote(eid, role):
                    continue
                for axis, (value, refs) in schedule[scope].items():
                    # Keep matching reading IDs when available. Sheet sources stand on their own.
                    readings = [k for k, q in self.proposals.items() if q["element"] == eid
                                and q["status"] in ("usable", "duplicate") and self.read[k][3] == value
                                and self.ledger[k]["status"] == "unresolved"]
                    self.bind(role, axis, value, readings + refs, "signed_axes", scope=scope)
            self.section_children(sections)
            return
        owner = only(owners)
        if not owner:
            return
        d = {axis: value for axis, (value, _) in schedule["whole"].items()}
        supporting=defaultdict(list)
        for k,q in self.proposals.items():
            if q['element']!=owner or q['status'] not in ('usable','duplicate') or self.ledger[k]['status']!='unresolved':continue
            axis=only(a for a,rx in AXES.items() if re.search(r'\b(?:'+rx+r')\b',q['role'],re.I))
            if not axis or (q.get('purpose')!='overall' and not re.search(r'overall|total|габарит|общ\w*|כולל',q['role'],re.I)):continue
            if self.read[k][3]!=d[axis]:continue
            supporting[axis].append(k)
        role=self.records[owner]['family']
        if not self.promote(owner,role):return
        for axis, (value, refs) in schedule["whole"].items():
            self.bind(role, axis, value, supporting[axis] + refs, "signed_axes", scope="whole")
        if sections_only:
            return
        views={q['view'] for q in self.records[owner]['evidence']['outlines']}
        shared=[v for v in sorted(views) if all(any(self.read[k][1]==[v] for k in supporting[a])
                                              for a in ('width','height'))]
        if len(shared)<2:return
        proof=[k for a in ('width','height') for k in supporting[a]]
        self.reconcile()
        self.facts['registrations'].append(dict(views=shared,method='shared_envelope',owner=role,refs=proof))
        for v in shared:self.interior(owner,role,v,d)
        for v in shared:self.facade(owner,role,v,proof)

    def interior(self,owner,role,v,d):
        cols=self.records[owner]['evidence'].get('storage_columns',[])
        cols=[eid for eid in cols if self.box(eid,v) and usable(self.records[eid])]
        if len(cols)<2:return
        cols.sort(key=lambda eid:self.box(eid,v)[0])
        rows=[(k,q,self.read[k][3],centre(self.read[k][4])) for k,q in self.proposals.items()
              if self.read[k][1]==[v] and q['status']=='usable' and self.read[k][3]
              and (self.ledger[k]['status']=='unresolved' or self.ledger[k].get('role')=='datum')]
        widths=[]
        for eid in cols:
            x,y,r,b=self.box(eid,v)
            match=only((k,n,c) for k,q,n,c in rows if q['element']==eid and x<c[0]<r and
                       re.search(AXES['width'],q['role'],re.I))
            if not match:return
            widths.append(match)
        if max(c[1] for k,n,c in widths)-min(c[1] for k,n,c in widths)>25:return
        residual=d['width']-sum(n for k,n,c in widths)
        if not 0<=residual<.05*d['width']:return
        # Compare centre spacings with proportional widths, not an equal-bay template.
        scales=[(b[2][0]-a[2][0])*2/(a[1]+b[1]) for a,b in pairwise(widths)]
        if min(scales)<=0 or max(scales)>1.08*min(scales):return
        edges=[widths[0][2][0]-widths[0][1]*scales[0]/2]
        for k,n,c in widths:edges.append(edges[-1]+n*np.median(scales))
        for index,(eid,(k,n,c)) in enumerate(zip(cols,widths)):
            key=self.records[eid]['family']+'.'+str(index+1)
            if self.promote(eid,key,role) and self.bind(key,'width',n,[k],'labelled_columns'):
                if self.records[eid]['family']=='drawers':
                    self.drawer_stack(v,key,k,edges[index],edges[index+1],self.box(eid,v))
                self.facts['axes'].append((v,key,float(edges[index]),float(edges[index+1]),[k],'relative_1000'))
        if residual:self.choice(role+'.width_residual',residual,'mm',[k for k,n,c in widths],
                                'unallocated_envelope_difference',owner=role,axis='width',distribute=False,
                                not_extra_parts=True)
        # Split heights only for a distinct upper zone and a lower compartment.
        body=self.box(owner,v)
        height=[(k,q['element'],n,c) for k,q,n,c in rows if re.search(AXES['height'],q['role'],re.I)]
        upper=only((k,eid,n,c) for k,eid,n,c in height if eid!=owner and eid in self.records
                   and self.box(eid,v) and self.box(eid,v)[3]<=min(self.box(j,v)[1] for j in cols)+5
                   and overlap(body,self.box(eid,v))>.95 and self.records[eid]['evidence']['outlines'])
        if not upper:return
        k,eid,n,c=upper
        # A dimension on the interior can be labelled as belonging to the
        # leaf opposite it. Transfer only a unique, independently witnessed span.
        aligned=[(j,p,h) for j,p,h,u in height if u[1]>c[1] and abs(c[0]-u[0])<30
                 and 0<=d['height']-n-h<.06*d['height']]
        direct=[(j,h) for j,p,h in aligned if p==owner]
        lower=only(direct)
        if aligned and not direct:
            lower=self._cross_view_height(owner,role,v,d,n,aligned)
        if not lower or not self.promote(eid,'upper',role):return
        j,h=lower
        # A paired, aligned chain that closes against an independent height
        # supersedes a tentative level mark on that same span.
        for ref in (k,j):
            if self.ledger[ref].get('role')=='datum':
                self.ledger[ref]=dict(status='unresolved')
        self.bind('upper','height',n,[k],'adjacent_zone_heights')
        self.bind(role,'lower_height',h,[j],'adjacent_zone_heights')
        delta=d['height']-h-n
        self.facts['bands'].extend([(0,h,[j],role),(h,h+n,[k,j],'upper')])
        if delta:self.choice(role+'.height_residual',delta,'mm',[j,k],'unallocated_envelope_difference',
                             owner=role,axis='height',distribute=False,not_extra_parts=True)
        # Explicitly labelled fittings take precedence over resemblance to loose objects.
        upper_box=self.box(eid,v)
        if re.search(DRAWER,self.elements[eid]['name'],re.I) or any(
            upper_box[1]<=centre(b)[1]<=upper_box[3] for _,b in self.matches(v,DRAWER)):return
        gray=self.gray(v)
        px=[round(x*gray.shape[1]/1000) for x in edges]
        if px[0]<0 or px[-1]>gray.shape[1]:return
        _,t,_,bottom=rect(upper_box,gray)
        # Candidate boxes are search windows. Admit a nearby measured band edge,
        # still requiring a unique pair of lines within 5% of the printed height.
        span=(px[-1]-px[0])*n/sum(m for _,m,_ in widths)
        boxes=faces.inset_contents(gray,px,max(0,t-.15*span),bottom+.15*span,span)
        if boxes:
            self.choice('upper.contents','exclude_from_supply','choice',[k]+[x for x,_,_ in widths],
                        'repeated_isolated_silhouettes',view=v,regions=boxes,coordinate_unit='package_pixels',
                        owner='upper',classification='likely_loose',not_drawer_count=True)

    def drawer_stack(self,v,role,ref,left,right,box):
        # The caption establishes drawers. Repeated short centred bars inside
        # the column support a preliminary count, never a hardware order.
        gray=self.gray(v)
        l,t,r,b=rect([left,box[1],right,box[3]],gray)
        if not 0<=l<r<=gray.shape[1] or r-l<40:return
        tile=gray[t:b,l:r]
        def bars(threshold):
            hits=[]
            for y,z in intervals((tile<threshold).mean(1)>.10):
                if z-y>.05*(r-l):continue
                runs=intervals((tile[y:z+1]<threshold).any(0))
                if any(.12<(c-a)/(r-l)<.45 and abs(a+c-(r-l))<.13*(r-l) for a,c in runs):
                    hits.append(t+(y+z)/2)
            return hits
        a,b=bars(140),bars(165)
        if len(a)<3 or len(a)!=len(b) or max(abs(x-y) for x,y in zip(a,b))>3:return
        gaps=np.diff(a)
        if min(gaps)>.06*(r-l) and max(gaps)<1.12*min(gaps):
            regions=faces.bounded_stack(gray,l,r,a)
            if regions and regions[0][1]>=t and regions[-1][3]<=rect(box,gray)[3]:
                self.choice(role+'.visible_drawers',len(a),'count',[ref],'bounded_handle_rows',
                            view=v,rows_px=a,regions=regions,coordinate_unit='package_pixels',not_hardware=True)

    def _cross_view_height(self,owner,role,v,d,upper,aligned):
        registration=only(r for r in self.facts['registrations'] if r['method']=='shared_envelope'
                          and r['owner']==role and v in r['views'])
        if not registration:return
        peer=only(w for w in registration['views'] if w!=v)
        if not peer:return
        grid=self._facade_grid(owner,peer)
        if not grid:return
        target,edges=grid
        scale=(edges[-1]-edges[0])/d['width']
        return only((ref,h) for ref,proposed,h in aligned if proposed==target and
                    faces.tiers(self.gray(peer),edges,scale,[upper,h],d['height']-upper-h))

    def _facade_grid(self,owner,v):
        eid=only(k for k,row in self.records.items() if k!=owner and
                 (usable(row) or (row['hold']=='door motion unsupported' and not row['possible_same_as']
                                  and row['scope']=='review'))
                 and self.box(k,v) and row['evidence']['outlines']
                 and k in self.elements and re.search(r'front|facade|door panels|חזית|דלתות|фасад|дверц|створк',self.elements[k]['name'],re.I)
                 and overlap(self.box(k,v),self.box(owner,v))>.9)
        if not eid:return
        # Repeated strong boundaries spanning most of a face. Do not interpret
        # intervening dimension lines as divisions or infer a motion mechanism.
        gray=self.gray(v)
        l,t,r,b=rect(self.box(eid,v),gray)
        lines=[(a+c)/2 for a,c in intervals((gray[t:b]<165).mean(0)>.85)
               if c-a<.01*(r-l) and l-.04*(r-l)<a<r+.04*(r-l)]
        if not 3<=len(lines)<=80:return
        span=lines[-1]-lines[0]
        if abs(span/(r-l)-1)>.08:return
        candidates=[]
        for n in range(2,len(lines)):
            gap=span/n
            if all(min(abs(x-lines[0]-j*gap) for x in lines)<.035*gap for j in range(1,n)):
                candidates.append(n)
        if not candidates or max(candidates)<.75*(len(lines)-1):return
        count=max(candidates)
        return eid,[min(lines,key=lambda x:abs(x-lines[0]-i*span/count)) for i in range(count+1)]

    def facade(self,owner,role,v,proof):
        grid=self._facade_grid(owner,v)
        if not grid:return
        eid,edges=grid
        gray=self.gray(v)
        span=edges[-1]-edges[0]
        # An opening-type hold cannot invalidate an independently measured grid.
        # Motion stays unknown in each cell and in the original review.
        if self.records[eid]['hold']=='door motion unsupported':
            self.records[eid]['hold']=None
        if self.promote(eid,'fronts',role):
            count=len(edges)-1
            self.choice('fronts.columns',count,'count',proof,'repeated_full_height_boundaries',
                        view=v,edges_px=edges,not_door_count=True)
            dims=self.e['dimensions']
            zones=['upper.height',role+'.lower_height']
            if not all(k in dims for k in zones+[role+'.width',role+'.height']):return
            if any(self.read[k][1]==[v] for z in zones for k in dims[z]['refs']):return
            heights=[dims[z]['mm'] for z in zones]
            residual=dims[role+'.height']['mm']-sum(heights)
            match=faces.tiers(gray,edges,span/dims[role+'.width']['mm'],heights,residual)
            if not match:return
            cuts,rim=match
            cells=[dict(row=i+1,column=j+1,view=v,box=[x,a,y,b],unit='package_pixels',
                        height_ref=zones[i],nominal_height_mm=heights[i],motion='unknown',status='inferred')
                   for i,(a,b) in enumerate(pairwise(cuts)) for j,(x,y) in enumerate(pairwise(edges))]
            self.facts.setdefault('cells',{})['fronts']=cells
            self.choice('fronts.count',len(cells),'count',proof+[k for z in zones for k in dims[z]['refs']],
                        'continuous_grid_matching_internal_heights',view=v,rows_px=cuts,not_hardware=True)
            rem=self.facts['choices'].get(role+'.height_residual')
            if rim and rem and rem['working']==residual:
                rem.update(basis='visible_perimeter_difference')
                rem['details'].update(view=v,location='above_and_below_fronts',not_plinth=True,**rim)

    def paired(self):
        plan=only(v for v,a in self.z['roles'].items() if a=='plan_view')
        front=only(v for v,a in self.z['roles'].items() if a=='elevation')
        if not plan or not front:return
        self.images={v:self.gray(v)<236 for v in (plan,front)}
        def spans(v):
            return ticks.measured_rows(self.images[v],[(k,mm,b) for k,vs,t,mm,b,_ in self.ev['readings']
                if vs==[v] and self.ledger[k]['status'] in ('unresolved','duplicate')])
        top,face=spans(plan),spans(front)
        link=ticks.register(top,face)
        if not link:return
        zones,marks,controls=link
        zones_refs=[s['ref'] for s in zones]
        self.reconcile()
        self.facts['registrations'].append(dict(method='matching_partitions',views=[plan,front],
            refs=controls+zones_refs,front_points=marks,plan_points=[zones[0]['lo']]+[s['hi'] for s in zones]))
        w=self.images[front].shape[1]
        sides=[]
        for i,(seg,(left,right)) in enumerate(zip(zones,pairwise(marks))):
            # Map a region to a zone by its centre and verify a local function label.
            lo=1000*left/w;hi=1000*right/w
            candidates=[k for k,row in self.records.items() if usable(row) and self.box(k,front)
                        and lo<centre(self.box(k,front))[0]<hi
                        and row['family'] in ('drawers','cabinet','cold_storage_zone')]
            eid=only(candidates)
            if not eid:continue
            desc=self.elements[eid]['name']+' '+self.elements[eid]['kind']
            cold=bool(re.search(FUNCTIONS['cold_storage_zone'],desc,re.I))
            role='opening' if cold else 'base.'+str(i+1)
            rx=FUNCTIONS['cold_storage_zone'] if cold else DRAWER+'|'+BODY
            if not self.matches(front,rx,lo,hi):continue
            if self.ledger[self.canonical(seg['ref'])]['status']!='unresolved':continue
            if cold:
                # An opening is a reference region. Never add a carcass or appliance.
                self.z['source_scope'][eid]=self.records[eid]['scope']='context'
                self.e['observed_elements'][eid].update(scope='context',role='cold_storage_zone')
                self.records[eid]['purpose']='confirmed'
                self.records[eid]['evidence']['captions'].extend(
                    dict(ref=k,view=front,placement='registered_zone') for k,_ in self.matches(front,rx,lo,hi))
                for q in self.excluded:
                    if not re.search(rx,q['name']+' '+q['kind'],re.I):continue
                    if any(region['view']==front and overlap(region['box'],self.box(eid,front))>.85
                           for region in q['regions']):self.z['source_scope'][q['id']]='excluded'
                role+='.'+str(i+1)
            elif not self.promote(eid,role):continue
            axis='width' if cold else 'zone_width'
            if not self.bind(role,axis,seg['mm'],[seg['ref']],'aligned_zone'):continue
            self.facts['axes'].extend([(plan,role,seg['lo'],seg['hi'],[seg['ref']],'package_pixels'),
                                       (front,role,left,right,[seg['ref']],'package_pixels')])
            if cold:
                self.facts['components'][role]=dict(scope='context',claim=eid,kind='appliance_opening')
                continue
            depth=only(s for s in top if s['axis']=='y' and
                       ((i==0 and s['line']<seg['lo']) or (i==len(zones)-1 and s['line']>seg['hi']))
                       and any(v==front and lo<centre(b)[0]<hi and n==s['mm']
                               and re.search(AXES['depth'],t,re.I)
                               for _,vs,t,n,b,_ in self.ev['readings'] for v in vs))
            if depth:self.bind(role,'depth',depth['mm'],[depth['ref']],'plan_depth_with_callout')
            sides.append((role,eid,left,right))
        self.surfaces(plan,front,top,face)
        self.fronts(front,face,sides)

    def surfaces(self,plan,front,top,face):
        # A common elevation line carrying multiple adjacent measured surfaces.
        # A higher independent outline with its own callout is not a second worktop.
        w=self.images[front].shape[1]
        horizontal=[q for q in face if q['axis']=='x']
        for eid,row in self.records.items():
            if row['family']!='shelving' or not usable(row) or not self.box(eid,front):continue
            depths=[d for d in row['declared'] if d['axis']=='depth' and d['status']=='explicit']
            if len(depths)!=1:continue
            pairs=[(a,b) for a in horizontal for b in top if b['axis']=='x' and a['mm']==b['mm']
                   and self.proposals[a['ref']]['element']==eid and self.proposals[b['ref']]['element']==eid
                   and re.search(r'shelf|полк|מדף',self.proposals[a['ref']]['role'],re.I)]
            if len(pairs)!=1:continue
            a,b=pairs[0]
            if 'shelf' in self.ids and self.ids['shelf']!=eid:continue
            if not self.promote(eid,'shelf'):continue
            self.bind('shelf','width',a['mm'],[a['ref'],b['ref']],'registered_shelf')
            self.bind('shelf','depth',depths[0]['mm'],depths[0]['refs'],'labelled_depth')
            radii=[k for k,vs,t,mm,box,lane in self.ev['readings'] if vs==[plan]
                   and self.proposals[k]['element']==eid and re.search(r'\bR\s*=',t,re.I)
                   and any(n==mm and views==[front] and re.search(r'radius|רדיוס|радиус',text,re.I)
                           for _,views,text,n,_,_ in self.ev['readings'])]
            if len(radii)==1:self.bind('shelf','radius',self.read[radii[0]][3],radii,'radius_callout')
        for row in ticks.chains(face):
            if not all(re.search(r'counter|worktop|פלטה|столеш',self.proposals[x['ref']]['role'],re.I)
                       for x in row):continue
            for j,s in enumerate(row):
                lo,hi=s['lo']*1000/w,s['hi']*1000/w
                labels=self.matches(front,FUNCTIONS['worktop'],lo,hi)
                if not labels:continue
                labels=[(k,b) for k,b in labels if not any(overlap(b,c)>.8 and
                        c[2]-c[0]<.85*(b[2]-b[0]) for _,c in labels)]
                # Read depth under the local worktop heading, separately from
                # the base cabinet depth. Require a printed unit.
                candidates=[(k,mm) for k,vs,t,mm,b,_ in self.ev['readings'] if vs==[front]
                    and lo<centre(b)[0]<hi and re.search(AXES['depth'],t,re.I)
                    and re.search(UNIT,t,re.I) and self.proposals[k]['status'] in ('usable','duplicate')
                    and any(0<=b[1]-box[3]<40 and box[0]<=centre(b)[0]<=box[2] and min(abs(b[j]-box[j]) for j in (0,2))<32 for _,box in labels)]
                role='worktop.'+str(j+1)
                if len({n for k,n in candidates})!=1:continue
                key='derived.'+role
                if role in self.ids or key in self.z['source_scope']:continue
                if any(self.ledger[self.canonical(k)]['status']!='unresolved' for k in
                       [s['ref']]+[k for k,n in candidates]):continue
                self.ids[role]=key
                self.e.setdefault('component_sources',{})[key]=dict(role=role,refs=[x for x,_ in labels],
                    origin='registered_work_surface')
                self.bind(role,'width',s['mm'],[s['ref']],'worktop_region')
                self.bind(role,'depth',candidates[0][1],[k for k,n in candidates],'worktop_callout')
                self.facts['components'][role]=dict(kind='surface_region',not_piece_count=True)

    def fronts(self,v,spans,sides):
        ink=self.images[v];h,w=ink.shape
        if not sides:return
        vertical=[s for s in spans if s['axis']=='y']
        # A front height needs matching drawn top/bottom edges across the run.
        def edge(y,left,right):
            return ink[max(0,round(y)-1):round(y)+2,round(left):round(right)].any(0).mean()>.81
        candidates=[s for s in vertical if all(edge(y,a,b) for y in (s['lo'],s['hi'])
                                                for _,_,a,b in sides)]
        if not candidates:return
        main=max(candidates,key=lambda s:s['mm'])
        t,b=main['lo'],main['hi'];scale=(b-t)/main['mm']
        if b-t<20:return
        ref=main['ref']
        # The shared extent belongs to the front row, not one specific drawer.
        role='front_row'
        self.facts['components'][role]=dict(kind='shared_front_zone',members=[r for r,_,_,_ in sides])
        self.bind(role,'height',main['mm'],[ref],'shared_horizontal_edges')
        floor=0
        if 'plinth' in self.ids:
            pid=self.ids['plinth']
            possible=[(k,self.read[k][3]) for k,q in self.proposals.items()
                      if q['element']==pid and self.read[k][1]==[v] and self.read[k][3]
                      and re.search(AXES['height'],q['role'],re.I)
                      and q['status']=='usable' and self.ledger[k]['status']=='unresolved']
            base=only((k,n) for k,n in possible if b+n*scale<h-1 and
                      all(edge(b+n*scale,l,r) for _,_,l,r in sides))
            if base:
                k,floor=base
                self.bind('plinth','height',floor,[k],'labelled_base_at_scale')
                self.facts['bands'].append((0,floor,[k],'plinth'))
        self.facts['bands'].append((floor,floor+main['mm'],[ref],role))
        strip=ink[round(t)+2:round(b)-1]
        boundaries=[(l+r)/2 for l,r in intervals(strip.mean(0)>.92) if r-l<=4]
        chains=[(line,pts) for line,pts in ticks.tick_rows(ink) if b<line<=b+(b-t)]
        labels_mm=[(k,n,centre(box)[1]*h/1000,(box[3]-box[1])*h/1000)
                   for k,vs,_,n,box,_ in self.ev['readings'] if vs==[v] and n and n>0
                   and self.proposals[k]['status'] in ('usable','duplicate')]
        margins=defaultdict(list)
        for key,eid,a,u in sides:
            edges=[x for x in boundaries if a-2<=x<=u+2]
            cells=[]
            for x,y in pairwise(edges):
                if y-x<max(10,.06*(u-a)):continue
                rows=[(l+r)/2 for l,r in intervals(ink[:,round(x)+2:round(y)-1].mean(1)>.90)
                      if t-2<=l<=b+2]
                if len(rows)<2 or abs(rows[0]-t)+abs(rows[-1]-b)>4:continue
                cells.append((x,y,rows))
            if not cells:continue
            tile=sum(y-x for x,y,_ in cells)
            if tile<.85*(u-a):continue
            refs=[ref]+self.e['dimensions'][key+'.zone_width']['refs']
            self.choice(key+'.visible_width',round(tile/scale,1),'mm',refs,'scaled_visible_fields',
                        not_carcass_width=True,view=v,edges=[(x,y) for x,y,_ in cells])
            doors=[];drawers=[]
            for x,y,lines in cells:
                if len(lines)>2:
                    labels=self.matches(v,DRAWER,1000*x/w,1000*y/w)
                    if all(any(l<centre(box)[1]*h/1000<r for _,box in labels) for l,r in pairwise(lines)):
                        drawers.extend([[x,l,y,r] for l,r in pairwise(lines)])
                else:
                    # A single tall field with a matching horizontal span supports
                    # a front count, not any opening mechanism.
                    if any(s['axis']=='x' and abs(s['lo']-x)+abs(s['hi']-y)<3 for s in spans):
                        doors.append([x,t,y,b])
            # A missing tick label may be bridged by an adjacent equal-height,
            # equal-width outlined field, as an assumption only.
            direct=doors.copy()
            for x,y,lines in cells:
                if len(lines)!=2 or [x,t,y,b] in direct:continue
                if any(min(abs(x-r),abs(y-l))<=2 and abs((r-l)-(y-x))<=2 for l,_,r,_ in direct):
                    doors.append([x,t,y,b])
            for label,items in [('drawers',drawers),('tall_fronts',doors)]:
                if items:self.choice(key+'.'+label,len(items),'count',refs,'closed_front_fields',
                    regions=items,view=v,coordinate_unit='package_pixels',not_hardware=True)
            for side,l,r,width,lines,readings in faces.edge_strips(boundaries,cells,chains,labels_mm,scale):
                if not any((x==r if side=='left' else y==l) for x,_,y,_ in drawers+doors):continue
                margins[l,r].append(dict(view=v,box=[l,t,r,b],unit='package_pixels',owner=key,
                    owner_id=eid,side=side,width_mm=width,height_ref='front_row.height',
                    chain_rows_px=lines,chain_refs=readings,status='inferred',not_extra_board=True))
            for i,s in enumerate(self.ev['sheet_text']):
                note=re.search(r'(?:כל הארונות|each cabinet|кажд\w* шкаф\w*)\s*[:\-]?\s*(\d+)\s*(?:מדפים|shelves|полк\w*)',s,re.I)
                if note and int(note[1])>0 and doors:
                    self.choice(key+'.shelves',int(note[1]),'count',['sheet.'+str(i)]+refs,
                                'per_cabinet_note',per_enclosure=True)
                    break

        # One visible edge cannot be charged to both adjoining enclosures.
        unique=[rows[0] for rows in margins.values() if len(rows)==1]
        group='derived.closure'
        if not unique or 'closure' in self.ids or group in self.z['source_scope']:return
        self.ids['closure']=group
        self.e.setdefault('component_sources',{})[group]=dict(role='closure',refs=[],
            origin='registered_edge_fields',purpose='review',edge_fields=unique)
        self.facts.setdefault('cells',{})['closure']=unique
        self.facts['components']['closure']=dict(kind='edge_faces',not_piece_count=True)
        evidence=sorted({k for cell in unique for k in cell['chain_refs']})
        self.choice('closure.count',len(unique),'count',[ref]+evidence,'paired_edge_dimension_chains',
                    view=v,interpretation='likely_closure_faces',not_piece_count=True,
                    included_in_run=True,not_deducted_from_zone=True)

def augment(pack,raw,z,views=None):
    """Partial vector registrations do not settle scope or every axis."""
    if (z.get('profile')!='general'
            or any(k in z for k in ('casework','wall_set','stack','wall_registration'))):return
    obj=Evidence(pack,raw,z)
    initial_dims=set(obj.e['dimensions'])
    initial_ids=dict(obj.ids)
    if not obj.e['dimensions']:
        obj.schedule(sections_only="assembly" in z)
        # An assembly of unmeasured components can still have a signed envelope.
        # Preserve its existing registration. Never run a second geometry search.
        if 'assembly' not in z:obj.captioned_casework()
    if 'assembly' not in z and not obj.facts['registrations'] and not obj.e['dimensions']:
        elevations=sorted(v for v,a in z['roles'].items() if a=='elevation')
        plan=only(v for v,a in z['roles'].items() if a=='plan_view')
        if plan and len(elevations)>1:
            from . import multi_projection
            multi_projection.register(obj,plan,elevations)
        else:obj.paired()
    if 'assembly' not in z:obj.keep_supported()
    if views and 'assembly' not in z:
        from .measured_case import register
        register(obj,views)
    obj.direct_assignments()
    if (not any(obj.facts.values()) and initial_dims==obj.e['dimensions'].keys()
            and initial_ids==obj.ids):return
    z['drawing_links']=obj.facts
    for eid,claim in z.get('claims',{}).items():
        claim['scope']=z['source_scope'][eid]
        if eid in obj.ids.values():claim['role']=only(r for r,k in obj.ids.items() if k==eid)
    for eid,row in obj.records.items():
        if row['scope']!='make':continue
        row['bindings']=verified_bindings(z,eid,obj.ev)
        row['dimensions']='has_verified_bindings' if row['bindings'] else 'unverified'
    validate(z,obj.ev)

def spatial_links(g):
    data=g.z['drawing_links']
    for key,info in data['components'].items():g.node(key,**info)
    for view,zone,lo,hi,refs,unit in data['axes']:
        g.axis(view,'x',zone,lo,hi,refs,unit)
    for view,axis,zone,lo,hi,refs in data.get('plan_axes',[]):
        g.axis(view,axis,zone,lo,hi,refs,'package_pixels')
    for level in data.get('level_chains',[]):
        g.band(level['low'],level['high'],level['refs'],members=level['members'],
               view=level['view'],status='relative_from_common_datum')
    for low,high,refs,zone in data['bands']:
        g.band(low,high,refs,zone=zone,status='relative_from_base')
    for child,parent in g.z['effective']['parents'].items():
        if child in g.nodes and parent in g.nodes:
            g.link(child,'part_of',parent,[g.nodes[child]['claim']])
