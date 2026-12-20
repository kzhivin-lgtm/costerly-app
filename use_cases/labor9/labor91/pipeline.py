from collections import defaultdict
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor

from .. import lab
from .. import understanding_handoff as handoff
from . import project,front,blocks,access

VERSION='labor9.1'


def understand(p,context):
    handoff.validate(p)
    lab.require(p['version']==handoff.VERSION,'requires current Understanding')
    lab.require(context['document']==p['source']['document'] and p['sha256'] in context['inputs'],
                'foreign project context')
    route,clauses,pending=handoff._contract_fields(p,project=context)
    result=dict(version=VERSION,service_access=access.interpret(p),input=p['sha256'],source=p['source'],project_type=context,
                routing=route,source_requirements=clauses,pending={**p['pending'],**pending})
    result['readiness']='ready_with_assumptions' if p['assumptions'] or any(result['pending'].values()) else 'ready'
    return dict(result,sha256=lab.snapshot_digest(result))


def prepare(p,u,stage):
    lab.require(stage in ('front','blocks','geometry') and p['sha256']==u['input'],'invalid consumer or input')
    lab.require(lab.snapshot_digest({k:v for k,v in u.items() if k!='sha256'})==u['sha256'],'modified routing')
    data=handoff.stage_input(p,stage)
    for k in ('project_type','routing','source_requirements','pending','readiness'):
        data[k]=deepcopy(u[k])
    data['service_access']=deepcopy(u.get('service_access',{}))
    data['packet_sha256']=u['sha256']
    if stage=='front':
        # Only compare known aspect ratios to orthographic outlines. Never
        # convert pixel spans into production dimensions at this stage.
        data['aspect_checks']={}
        data['explicit_spans']={}
        for dim in p['dimensions'].values():
            if (dim.get('element') and dim.get('role') in ('width','front_interval')
                    and dim['status']=='confirmed' and dim['origin']=='explicit' and dim['mm']>0):
                data['explicit_spans'].setdefault(dim['element'],{})[dim['role']]=dict(
                    mm=dim['mm'],refs=dim['refs'],views=sorted({v for ref in dim['refs']
                    for v in p['readings'].get(ref,{}).get('views',())}))
        data['span_checks']={}
        for chain in data['projection_intervals']:
            if chain.get('axis')!='x' or chain.get('unit')!='package_pixels':
                continue
            scales=[]
            refs=[]
            for span in chain['intervals']:
                dims=[p['dimensions'].get(span['zone']+'.'+key,{}) for key in ('width','zone_width')]
                matches=[d for d in dims if d.get('status')=='confirmed' and d['origin']=='explicit'
                         and set(d['refs']).intersection(span['refs']) and d['mm']>0]
                if len(matches)==1:
                    scales.append((span['end']-span['start'])/matches[0]['mm'])
                    refs.extend(span['refs'])
            if len(scales)>=2 and min(scales)>0 and max(scales)<=1.03*min(scales):
                data['span_checks'][chain['view']]=dict(scale=sum(scales)/len(scales),refs=refs)
        for eid,e in p['elements'].items():
            if e['scope']!='make' or not e['role']:
                continue
            keys=[e['role']+'.'+axis for axis in ('width','height')]
            dims=[p['dimensions'].get(k,{}) for k in keys]
            if all(d.get('status')=='confirmed' and d['element']==eid and d['origin']=='explicit' for d in dims):
                data['aspect_checks'][eid]=dict(ratio=dims[0]['mm']/dims[1]['mm'],refs=keys)
            width=dims[0]
            if width.get('status')=='confirmed' and width['origin']=='explicit' and width['element']==eid:
                for view,check in data['span_checks'].items():
                    if any(view in p['readings'].get(ref,{}).get('views',[]) for ref in width['refs']):
                        check.setdefault('spans',{})[eid]=dict(px=width['mm']*check['scale'],refs=width['refs'])
        data['front_zones']={k:v for k,v in p['spatial']['zones'].items() if v.get('kind')=='front_region'}
    return data


def run_item(p,context,images=None,reading=None):
    u=understand(p,context)
    f=front.build(prepare(p,u,'front'),images,reading)
    b=blocks.build(prepare(p,u,'blocks'),f)
    return dict(understanding=u,front=f,blocks=b)


def run(packets,*,workers=1,images=None,readings=None):
    """Only independent items run concurrently, with file context frozen first."""
    by_doc=defaultdict(list)
    for p in packets.values():
        handoff.validate(p)
        by_doc[p['source']['document']].append(p)
    lab.require(len({p['source']['package'] for p in packets.values()})==len(packets),
                'duplicate input package')
    contexts={doc:project.classify(group) for doc,group in by_doc.items()}
    def one(key):
        p=packets[key]
        return key,run_item(p,contexts[p['source']['document']],images[key] if images is not None else None,
                            readings[key] if readings is not None else None)
    if workers==1:
        return dict(map(one,sorted(packets)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one,sorted(packets)))


def run_geometry_parts(stages, images=None, *, door_grain=None):
    """Explicit local continuation of one completed Front/Blocks snapshot."""
    from . import geometry, parts
    g, resolved = geometry.resolve(stages, images)
    bill = parts.compile_parts(g, resolved, door_grain=door_grain)
    return dict(geometry=resolved, parts=bill)

def run_parts_check(stages, images, *, catalog, settings, monthly, machinery, hourly_rate,
                    input_row=None, door_grain=None):
    """Explicit local replay. Never invoked by File Review or preview reruns."""
    from . import parts_check
    return parts_check.run(stages,images,input_row=input_row,door_grain=door_grain,
                           catalog=catalog,settings=settings,monthly=monthly,
                           machinery=machinery,hourly_rate=hourly_rate)

def run_document(items, *, object_order, **pricing):
    """One offline document from saved stages, with an independent expected roster."""
    from . import document, parts_check
    records = []
    for item in items:
        _, _, report, row = parts_check.prepare_item(company_id=pricing["catalog"]["company_id"], **item)
        records.append((report,row))
    return document.price_checked(records, object_order=object_order, **pricing)
