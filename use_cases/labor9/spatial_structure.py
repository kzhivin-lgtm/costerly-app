"""Evidence-linked spatial zones for Understanding. No cut sizes or manufacturing counts."""
from collections import defaultdict
from itertools import pairwise
import re
from . import lab
from .casework_resolution import centre,only
from .general_resolution import has

def inside(box,point):
    return all(a<=p<=b for a,p,b in zip(box[:2],point,box[2:]))

def agreement(a,b,tol):
    return len(a)==len(b) and all(abs(x-y)<=tol for x,y in zip(a,b))

class Structure:
    def __init__(self,pack,z):
        lab.require(z['source']==lab.snapshot_digest(pack) and not z['ready_for_blocks'],'invalid spatial source')
        self.z=z
        self.ev=pack['evidence']
        self.nodes={}
        self.links=[]
        self.axes=defaultdict(list)
        self.review=[]
        self.bands=[]
        self.runs=[]
        self.units={}
    def node(self,key,**facts):
        self.nodes.setdefault(key,{}).update(facts)
    def link(self,a,relation,b,refs,**extra):
        lab.require(a!=b and refs and a in self.nodes and b in self.nodes,'unbound spatial relation')
        self.links.append(dict(a=a,relation=relation,b=b,refs=refs,**extra))
    def axis(self,view,axis,key,lo,hi,refs,unit="page_points"):
        lab.require(hi>lo and refs and key in self.nodes,'invalid interval')
        lab.require(self.units.setdefault(view,unit)==unit,'mixed coordinate systems')
        self.axes[view,axis].append((lo,hi,key,refs))
    def band(self,low,high,refs,**info):
        lab.require(0<=low<high and refs,'invalid levels')
        b=dict(lower_mm=low,upper_mm=high,interval_mm=high-low,refs=refs,**info)
        self.bands.append(b)
        return b
    def finish(self):
        axes=[]
        adjacency=defaultdict(set)
        for (v,axis),rows in sorted(self.axes.items()):
            rows=sorted(rows)
            # Sum only continuous, top-level, explicitly dimensioned intervals.
            if axis=='x':
                main=[row for row in rows if not any(a<=row[0] and row[1]<=b and (a,b)!=(row[0],row[1])
                       for a,b,_,_ in rows)]
                group=[]
                for row in main+[None]:
                    eligible=row and self.nodes[row[2]].get('scope')!='context' and self.nodes[row[2]].get('width',{}).get('mm')
                    if group and (not eligible or abs(group[-1][1]-row[0])>.5):
                        if len(group)>1 and len({r[2] for r in group})==len(group):
                            names=[r[2] for r in group]
                            self.runs.append(dict(view=v,zones=names,span_mm=sum(self.nodes[n]['width']['mm'] for n in names),
                                                  refs=[k for r in group for k in r[3]],status='drawing_extent_only'))
                        group=[]
                    if eligible:group.append(row)
            axes.append(dict(view=v,axis=axis,unit=self.units[v],intervals=[dict(start=l,end=r,zone=k,refs=refs) for l,r,k,refs in rows]))
            # Coordinates are local to the projection. Opposite faces can reverse horizontal order.
            for i,(l,r,a,refs) in enumerate(rows):
                for x,y,b,other in rows[i+1:]:
                    if a==b:continue
                    if agreement((l,r),(x,y),.3):continue
                    if abs(r-x)<=.5:
                        if axis=='x':adjacency[tuple(sorted([a,b]))].add(v)
                        self.link(a,'left_of' if axis=='x' else 'above',b,refs+other,view=v)
                    elif l<=x and y<=r:
                        self.link(b,'within_span',a,refs+other,view=v)
            for a,b in pairwise(rows):
                if a[2]==b[2]:continue
                if abs(a[1]-b[0])<.5:continue
                if a[0]<b[0]<a[1]<b[1]:self.review.append(dict(reason='partial_overlap',view=v,zones=[a[2],b[2]]))
        if 'assembly' in self.z or 'stack' in self.z or 'wall_set' in self.z:
            from .assembly_registration import projection_axes
            axes.extend(projection_axes(self.z))
        return dict(source=self.z['source'],item=self.ev['item'],quantity=self.ev['quantity'],
                    zones=self.nodes,relations=self.links,runs=self.runs,
                    adjacent=[dict(zones=list(k),views=sorted(v)) for k,v in sorted(adjacency.items())],projection_intervals=axes,vertical_bands=self.bands,
                    review=self.review,ready_for_blocks=False)

def levels_for_box(box,frame,datums,scale):
    """Require independently marked edges on this view and a consistent physical scale."""
    pairs=[]
    for edge in (box[1],box[3]):
        candidates=[]
        for k,mm in datums.items():
            if k not in frame['readings']:continue
            b=frame['readings'][k][0];h=b[3]-b[1]
            # Level labels sit below their triangular marker. Do not snap across distant bays.
            if not box[0]-(box[2]-box[0])<=centre(b)[0]<=box[2]+(box[2]-box[0]):continue
            if 0<b[1]-edge<=2*h:candidates.append((mm,k))
        if len({n for n,k in candidates})!=1:return
        pairs.append((candidates[0][0],sorted(k for n,k in candidates)))
    (hi,top),(lo,bottom)=pairs
    if hi>lo and abs((box[3]-box[1])/(hi-lo)/scale-1)<.04:
        return lo,hi,bottom+top

def zones_in_bay(g,owner,s,ref,view,frame,datums,ground,labels):
    """An upper door needs a closed outline, an in-bay label, registered levels and aligned lower evidence."""
    left,right=s['lo'],s['hi']
    width=right-left
    scale=width/s['mm']
    shapes=sorted(set(frame['quads']))
    candidates=[]
    for box in shapes:
        if not agreement(box[::2],(left,right),max(.8,.006*width)):continue
        refs=[k for k,(b,t) in labels.items() if has('door',t) and inside(box,centre(b))]
        levels=levels_for_box(box,frame,datums,scale)
        if levels:candidates.append((box,refs,levels))
    if not candidates:return
    if len(candidates)>1:
        g.review.append(dict(zone=owner,reason='ambiguous_front_bounds'));return
    box,refs,(lo,hi,level_refs)=candidates[0]
    sub=owner+('.upper_front' if refs else '.upper_region')
    g.node(sub,kind='door_zone' if refs else 'unclassified_region',view=view,outline=list(box),label_refs=refs,
           projected_width_mm=s['mm'],width_ref=ref,scope='review',depth_mm=None)
    g.band(lo,hi,level_refs,zone=sub,status='derived')
    g.link(sub,'aligned_with',owner,[ref,*refs],view=view)
    # An array of thin horizontal marks is not a bill of shelves.
    if ground is None or not lo or abs((ground-box[3])/scale/lo-1)>.04:return
    rows=[q for q in shapes if box[3]<q[1]<q[3]<=ground+.5 and
          left-1<=q[0]<q[2]<=right+1 and q[2]-q[0]>.7*width and q[3]-q[1]<.08*width]
    if len(rows)<2 or any(not agreement(a[::2],b[::2],1) for a,b in pairwise(rows)):return
    if max(q[3] for q in rows)-min(q[1] for q in rows)<.5*(ground-box[3]):return
    lower=(left,box[3],right,ground)
    lower_refs=[k for k,(b,t) in labels.items() if inside(lower,centre(b)) and
                (has('shelving',t) or re.search(r'גב קשתי|סרגלי עץ|arched back|wood battens|рейки|дугообразн',t,re.I))]
    if not lower_refs or owner not in g.z['effective']['elements']:return
    g.node(owner,lower_outline=list(lower),visible_horizontal_rows=len(rows),horizontal_marks=[list(q) for q in rows])
    g.link(sub,'above',owner,refs+lower_refs+level_refs,view=view)
    g.band(0,lo,level_refs,zone=owner,status='inferred_floor',ground_line=ground)
    for k,(b,t) in labels.items():
        if 'lighting' in g.nodes and inside(lower,centre(b)) and has('lighting',t) and re.search(
                r'לכל הגובה|full height|всю высот',t,re.I):
            g.link('lighting','in_lower_zone',owner,[k],view=view)

def registered(g,views):
    z=g.z;e=z['effective'];index=e['dimension_sources']
    spans=z['vector_evidence']['spans']
    for role,eid in e['elements'].items():g.node(role,claim=eid)
    for name,d in e['dimensions'].items():
        if d.get('status','confirmed')!='confirmed':
            g.review.append(dict(reason='unresolved_boundary',dimension=name,refs=d['refs']))
            continue
        owner=d['owner']
        g.node(owner,**{d['role']:dict(mm=d['mm'],refs=d['refs'])})
    if 'drawing_links' in z:
        from .drawing_evidence import spatial_links
        spatial_links(g)
        # Leaf cells or a new caption alone must not disable the measured plan.
        if any(z['drawing_links'].get(key) for key in ('axes','plan_axes','registrations')):return
    datums={k:q['mm'] for k,q in z['measurements'].items() if q.get('role')=='datum' and q['status']=='confirmed'}
    if 'wall_set' in z:
        from . import wall_ensemble
        wall_ensemble.spatial_links(g)
        return
    if 'stack' in z:
        from .stacked_casework import spatial_links
        spatial_links(g)
        return
    if 'assembly' in z:
        from .assembly_registration import spatial_links as assembly_links
        assembly_links(g)
        return
    if 'wall_registration' in z:
        from .wall_zones import spatial_links
        spatial_links(g,z['wall_registration'])
    if 'casework' in z:
        from .casework_zones import spatial_links as casework_links
        casework_links(g,z['casework'])
    for k,s in spans.items():
        if s['projection']!='plan_view' or s['axis']!='x':continue
        row=z['measurements'][k];owner=row.get('owner')
        if row['status']=='context' and owner and owner not in g.nodes:g.node(owner,scope='context')
        if not owner or owner not in g.nodes:continue
        if row['status']!='context' and k not in g.nodes[owner].get('width',{}).get('refs',[]):continue
        g.axis(s['view'],'x',owner,s['lo'],s['hi'],[k])
    for v,registered_views in z['registration'].items():
        w=only(registered_views)
        if not w or w not in views or v not in views:continue
        frame=views[w]
        labels={k:q for k,q in frame['labels'].items() if k not in z['weak_ocr']}
        ground=set()
        for name,d in index['geometry'].items():
            if d.get('method')!='adjacent_vertical_spans':continue
            owners=[z['measurements'][key]['owner'] for key in d['refs']]
            chain=[]
            for owner in owners:
                h=g.nodes[owner].get('height',{})
                key=only(k for k in h.get('refs',[]) if spans[k]['view']==w)
                if key:chain.append((key,spans[key],owner))
            if len(chain)!=len(owners) or any(abs(a[1]['hi']-b[1]['lo'])>.3 for a,b in pairwise(chain)):continue
            if sum(s['mm'] for _,s,_ in chain)!=d['mm'] or chain[-1][2]!='plinth':continue
            for key,s,owner in chain:g.axis(w,'y',owner,s['lo'],s['hi'],[key])
            ground.add(chain[-1][1]['hi'])
            g.node(owners[0],height_with_base=d)
        for l,r,owner,refs in g.axes[v,'x']:
            if g.nodes[owner].get('scope')=='context':continue
            from .view_registration import projected
            s=projected(spans[refs[0]],z.get('transforms',{}).get(v,{}).get(w))
            zones_in_bay(g,owner,s,refs[0],w,frame,datums,only(ground),labels)
            fixed=[k for k,(box,t) in labels.items() if s['lo']<=centre(box)[0]<=s['hi'] and has('fixed',t)]
            if fixed:g.node(owner,kind='fixed_strip',label_refs=fixed,scope='review')
            for role in ('worktop','curved_end'):
                if role not in g.nodes:continue
                marks=[k for k,(box,t) in labels.items() if s['lo']<=centre(box)[0]<=s['hi'] and has(role,t)]
                mirrored=[k for k,(box,t) in views[v]['labels'].items() if l<=centre(box)[0]<=r
                          and k not in z['weak_ocr'] and has(role,t)]
                if marks and mirrored:g.link(role,'in_span',owner,refs+marks+mirrored,view=w)
        # A strip may run behind several bays. Do not make it a child of the first one.
        for role,node in g.nodes.items():
            for key in node.get('depth',{}).get('refs',[]):
                d=spans[key]
                if d['view']!=v:continue
                strips=[q for q in views[v]['quads'] if agreement(q[1::2],(d['lo'],d['hi']),.35)
                        and q[0]<d['line']<q[2] and any(inside(q,centre(b)) and has(role,t)
                            for k,(b,t) in views[v]['labels'].items() if k not in z['weak_ocr'])]
                strip=only(strips)
                if not strip:continue
                for a,b,other,refs in g.axes[v,'x']:
                    if role!=other and min(strip[2],b)-max(strip[0],a)>1:
                        g.link(role,'overlaps_projection',other,[key]+refs,view=v)
    # A section caption and a corroborated body height link local details to the right body.
    for view,f in views.items():
        if z['roles'][view]!='section':continue
        texts={k:t for k,(b,t) in f['labels'].items() if k not in z['weak_ocr']}
        targets=[r for r,node in g.nodes.items() if 'height' in node and
                 any(spans[k]['view']==view for k in node['height']['refs']) and
                 any(has(r,t) and re.search(r'חתך|section|разрез',t,re.I) for t in texts.values())]
        body=only(targets)
        if not body:continue
        caption=[k for k,t in texts.items() if has(body,t) and re.search(r'חתך|section|разрез',t,re.I)]
        for role in ('outlet','worktop'):
            if role not in g.nodes:continue
            refs=[k for k,t in texts.items() if has(role,t)]
            if role=='worktop':
                refs.extend(k for k in z['specifications'].get('top_offset',{}).get('refs',[]) if k in texts)
            if refs:g.link(role,'in_section_of',body,caption+refs,view=view)

def from_layout(g,layers):
    e=g.z['effective'];layout=e['layout'];facts=e['dimension_sources']
    for name,eid in e['elements'].items():g.node(name,claim=eid)
    for key,d in facts['explicit'].items():
        owner,_,role=key.partition('.')
        if owner in g.nodes and role in ('width','depth') and d['status']=='confirmed':
            g.node(owner,**{role:dict(mm=d['mm'],refs=d['refs'])})
    for key,d in facts['geometry'].items():
        owner,_,role=key.partition('.')
        if owner in g.nodes and role=='width':g.node(owner,scaled_width=dict(mm=d['mm'],refs=d['refs']))
    c=layout['cabinet']
    for view,b in layout['batten_bounds_px'].items():
        g.axis(view,'x','library',b[0],b[2],[view],'package_pixels')
    g.axis(c['view'],'x','cabinet',c['bounds_px'][0],c['bounds_px'][2],c['refs'],'package_pixels')
    g.node('library',visible_horizontal_rows=layout['visible_shelf_rows'])
    # Preserve native directions for opposing views. A plan seen twice does not create a second cabinet.
    for view,f in g.z['vector_evidence']['plans'].items():
        g.axis(view,'x','cabinet',f['boxes'][0][0],f['boxes'][-1][2],[view])
        g.axis(view,'x','library',f['library']['lo'],f['library']['hi'],[f['library']['key']])
    for i,(a,b) in enumerate(pairwise(c['front_edges_px']),1):
        zone='cabinet.front.'+str(i)
        g.node(zone,kind='front_region',bounds=[a,b],view=c['view'])
        g.link(zone,'within_span','cabinet',c['refs'],view=c['view'])
        for feature,note in c['notes'].items():
            refs=[q['ref'] for q in note if i in q['fronts']]
            if refs:
                if feature not in g.nodes:g.node(feature,kind='annotation')
                g.link(feature,'marked_on',zone,refs,view=c['view'])
    low=layout['top_level_mm'];high=layout['upper_reference_mm']
    g.band(0,low,layout['level_refs'],zones=['cabinet','library'],status='inferred_floor')
    g.band(low,high,layout['level_refs'],zone='above_joinery',status='reference_only')
    for zone,info in layers['scope_assessment'].items():
        g.node(zone,scope=info['status'],kind='cladding_candidate')
    if 'above_joinery' in g.nodes:
        for zone in ('cabinet','library'):g.link('above_joinery','above',zone,layout['level_refs'],status='reference_only')

def from_anchors(g,anchors):
    lab.require(anchors['source']==g.z['source'],'foreign anchors')
    e=g.z['effective'];dims=e['dimensions']
    for owner,group in dims.items():
        d=group.get('width',group.get('run_width'))
        if not d:continue
        k=d['refs'][0]
        m=anchors['marks'][k]
        if m.get('axis')!='x':continue
        g.node(owner,width=d)
        g.axis(m['view'],'x',owner,m['start'],m['end'],[k],'package_pixels')
    if e['clad_existing_door'] and 'opening' in g.nodes:g.node('opening',kind='door_cladding')
    if e['cabinet'] and 'cabinet' in g.nodes:
        g.node('cabinet',profile=e.get('cabinet_profile'))
        d=dims['cabinet'];base=d.get('base_level');height=d.get('height')
        if base and height:
            g.band(base['mm'],base['mm']+height['mm'],list(dict.fromkeys(base['refs']+height['refs'])),zone='cabinet',status='derived')
    ys=sorted((d['mm'],d['refs']) for k,d in dims.get('wall',{}).items() if k.startswith('level_'))
    for (lo,a),(hi,b) in pairwise(ys):
        if hi>lo:g.band(lo,hi,a+b,zone='wall',status='reference_only')
    if e['kitchen']=='context':g.node('kitchen',scope='context')

def build(pack,z,*,views=None,layers=None,anchors=None):
    g=Structure(pack,z)
    if z.get('profile')=='general':registered(g,views)
    elif z['effective'].get('layout'):from_layout(g,layers)
    elif anchors is not None:from_anchors(g,anchors)
    else:g.review.append(dict(reason='no_registered_geometry'))
    return g.finish()
