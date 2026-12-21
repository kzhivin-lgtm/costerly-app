"""Run local Understanding on frozen inputs only. No outbound requests or downstream steps."""
import pymupdf
from . import lab,review_marks,casework_resolution as cr,casework_vectors as cv
from . import dimension_sources,scope_resolution as sr,panel_identity as pi

from .understanding_layers import represent,separate_components
from .spatial_structure import build
from .physical_boundaries import analyze

def run(pack,meta,raw,ref=None,left=(),*,source,projection_index=None):
    from pathlib import Path
    from . import geometry_channels
    lab.require(lab.snapshot_digest(pack)==meta['package_sha256'],'wrong package')
    blob=Path(source).read_bytes()
    lab.require(lab.digest(blob)==meta['source_sha256'],'wrong source')
    if all('frame' not in q and 'top_left_x' in q for q in meta['crop_frames'].values()):
        # Legacy inputs supply original rasters with view hints, not PDF render parameters.
        from . import resolution
        lab.validate(raw,pack['evidence'])
        anchors=resolution.prepare(pack)
        z=resolution.resolve(pack,raw,anchors)
        spatial=build(pack,z,anchors=anchors)
        return dict(z,spatial=spatial,boundaries=analyze(z,spatial))
    inspected=review_marks.inspect_inputs(pack,raw)
    local,roles,marks,features=inspected
    # A paired plan and facade can carry a dimensioned projecting unit regardless
    # of the crop format. Require a physical chain, not just a product name.
    if features['profiles'] and features['faces']:
        from . import resolution
        from .evidence_anchors import physical_evidence
        from .surface_checks import has
        title=features['sheet']['title']
        if has('cladding',title) and has('cabinet',title):
            anchors=dict(source=lab.snapshot_digest(pack),
                         **physical_evidence(local,marks=marks,shapes=features))
            if resolution.physical_chain(anchors,{q[0]:q for q in pack['evidence']['readings']}):
                z=resolution.resolve(pack,raw,anchors)
                # This early return bypasses the general vector branch. Only an
                # explicitly requested projection index needs native witnesses.
                if projection_index is not None:
                    from .cross_card import capture
                    with pymupdf.open(stream=blob,filetype='pdf') as doc:
                        frames=cv.extract(doc,pack,meta,edge_views=set(),stroke_views=set())
                    projection_index.update(capture(frames,z,meta))
                spatial=build(pack,z,anchors=anchors)
                return dict(z,spatial=spatial,boundaries=analyze(z,spatial))
    rev=review_marks.adjudicate(pack,raw,inspected=inspected)
    z=cr.resolve(pack,raw,rev)
    lab.require(z['prior_review']==lab.snapshot_digest(rev),'inconsistent checks')
    with pymupdf.open(stream=blob,filetype='pdf') as doc:
        # Depth and neighbouring outline checks need compound paths on the plan only.
        # Keep plan support when an incomplete paired layout falls back to general resolution.
        sections='section' in rev['roles'].values()
        surfaces=any('surface' in q for q in z.get('claims',{}).values())
        edge_views={v for v,role in rev['roles'].items() if (sections or surfaces) and role=='plan_view'}
        stroke_views={z['stack_candidates']['view']} if z.get('stack_candidates') else set()
        if z.get('assembly',{}).get('equipment'):
            edge_views.update(v for v,role in rev['roles'].items() if role=='plan_view')
        if z.get('stack_candidates',{}).get('fronts') and z['stack_candidates']['plan']:
            stroke_views.add(z['stack_candidates']['plan'])
        edge_views.update(stroke_views)
        views=cv.extract(doc,pack,meta,edge_views=edge_views,stroke_views=stroke_views)
        geometry_channels.attach(pack,rev['roles'],views,marks=marks)
        z=cv.refine(z,views)
        if 'vector_evidence' not in z:
            z=geometry_channels.pixel_overlay(pack,raw,rev,views) or z
        if 'vector_evidence' not in z:
            from .general_resolution import initial
            z=cv.refine(initial(pack,raw,rev),views)
        cr.revalidate(z,raw,pack['evidence'])
        from .element_resolution import resolve as resolve_elements
        separate_components(z,pack['evidence'])
        resolve_elements(pack,raw,rev,z)
        from .drawing_evidence import augment
        augment(pack,raw,z,views)
        if 'drawing_links' in z:cr.revalidate(z,raw,pack['evidence'])
        z=dimension_sources.classify(z,pack['evidence'])
        local=(dict(profile='general',panels=[],scope=z['source_scope'],side_links=[],bindings={})
               if z.get('raster_only') else sr.signals(doc,pack,meta,z))
        scope=sr.decide(local,ref)
        right=[]
        layout={} if z.get('raster_only') else z['effective']['layout'] or {}
        directions=pi.facing(doc,pack,meta,z) if layout else {}
        pages={m['view']:m['page'] for m in pack['media']}
        for v in layout.get('batten_bounds_px',{}):
            rows=pi.labelled_regions(doc,pack,meta,v,{x['ref'] for x in local['panels']})
            plan=cr.only(q for k,q in z['vector_evidence']['plans'].items() if pages[k]==pages[v])
            pi.dimension_faces(rows,plan['scale'])
            for row in rows:
                row['facing']=directions.get(v)
                row['id']=lab.snapshot_digest([meta['source_sha256'],row['mark'],v,row['box']])[:16]
            right.extend(rows)
    if projection_index is not None and not z.get("raster_only"):
        from .cross_card import capture
        projection_index.update(capture(views,z,meta))
    identities=pi.identify(list(left),right,z,rev,pack,dict(local=local))
    layers=represent(pack,raw,z,rev,scope,identities)
    spatial=build(pack,z,views=views,layers=layers)
    return dict(layers=layers,resolution=z,scope=scope,identity=identities,review=rev,spatial=spatial,
                boundaries=analyze(z,spatial,views))
