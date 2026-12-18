"""Evidence-based working scenarios. These never modify the recognition ledger."""
from collections import defaultdict
from itertools import combinations
from math import isclose, isfinite
import re
import base64
import io

import numpy as np
from PIL import Image
from .lab import require, digest, snapshot_digest
from .concepts import projection

ALL=('front','blocks','geometry')
BG=('blocks','geometry')
G=('geometry',)


def pointer(p,path):
    """Local packet references only, including source rows that have no OCR ID."""
    for key in path.split('/'):
        p=p[int(key)] if isinstance(p,list) else p[key]
    return p


def validate(p):
    for key,a in p['assumptions'].items():
        require(a['status']=='assumed' and a['target']==key and a['working'] is not None,
                'invalid assumption')
        require(a['basis'] and a['sources'] and a['affects'] and set(a['affects'])<=set(ALL),
                'untraceable assumption')
        for path in a['sources']:
            require(path.split('/')[0] in {'views','elements','evidence','spatial','relationships',
                    'boundaries','pending','dimensions','attributes','readings','requirements','observations'},
                    'not a local source')
            try:pointer(p,path)
            except (KeyError,IndexError,TypeError,ValueError) as error:
                raise ValueError('orphan assumption reference: '+path) from error
        if key in p['dimensions']:
            require(p['dimensions'][key]['status'] not in ('confirmed','derived'),'overwrites accepted size')
        band=a['range']
        if a['unit'] in ('mm','count'):
            require(isfinite(a['working']) and a['working']>=0,'invalid working number')
        if band:
            lo,hi=band['min'],band['max']
            require(band['kind'] and isfinite(lo) and isfinite(hi) and 0<=lo<=a['working']<=hi and lo<hi,
                    'invalid scenario range')
        require(a['working'] not in a['alternatives'],'working value duplicated')


class Book:
    def __init__(self,packet):
        self.p=packet
        self.rows={}

    def add(self,key,working,basis,refs,*,unit='choice',stages=ALL,alternatives=(),band=None,detail=None):
        if self.p['dimensions'].get(key,{}).get('status') in ('confirmed','derived'):return
        require(key not in self.rows,'competing rules for '+key)
        self.rows[key]=dict(target=key,status='assumed',working=working,unit=unit,basis=basis,
            sources=sorted(set(refs)),affects=list(stages),alternatives=list(alternatives),
            range=dict(kind=band[0],min=band[1],max=band[2]) if band else None,
            details=detail or {})


def plan_depth(ink,ends,width):
    """Estimate a projected outer depth only for a unique closed rectangle.
    Ignore nested frame lines. The interval models pixel rounding, not fabrication tolerance.
    """
    left,right=map(round,ends)
    span=right-left
    if not 0<=left<right<ink.shape[1] or span<24 or width<=0:return
    tile=ink[:,left:right+1]
    hits=np.flatnonzero(tile.mean(axis=1)>=.55)
    if not len(hits):return
    lines=[round(float(g.mean()),2) for g in np.split(hits,np.flatnonzero(np.diff(hits)>1)+1)]
    if len(lines)>100:return
    pairs=[]
    for y1,y2 in combinations(lines,2):
        if y2-y1<8:continue
        sides=tile[round(y1):round(y2)+1]
        if sides.mean()>.55:continue
        if min(sides[:,:2].mean(0).max(),sides[:,-2:].mean(0).max())>=.97:pairs.append((y1,y2))
    outer=[(a,b) for a,b in pairs if not any(c<=a and d>=b and (a,b)!=(c,d) for c,d in pairs)]
    if len(outer)!=1:return
    a,b=outer[0]
    return dict(edges=[a,b],mm=round(width*(b-a)/span,2),
                low=round(width*(b-a-1)/(span+1),2),high=round(width*(b-a+1)/(span-1),2))


def plan_support(p,z):
    # A calibrated inset in a wider measured run corroborates a plan even
    # when the view describes the whole room. Never use an elevation/section.
    v=z['view']
    view=p['views'][v]
    if view['content'] in ('Exterior','Interior','Registered elevation','Assembly overview'):return False
    if view['projection']=='Top view':return True
    if view['projection'] not in ('Room plan','Other'):return False
    description=projection(view.get('description',''))
    if description in ('section','elevation'):return False
    if view['projection']=='Other' and description!='plan_view':return False
    left,right=z['endpoints']
    for r in p['spatial']['relations']:
        if (r.get('view')!=v or r['relation']!='within_span' or r['a']!=z['zone']
                or not set(z['refs']).intersection(r['refs'])):continue
        for outer in p['boundaries']['measured']:
            if (outer.get('view')!=v or outer.get('zone')!=r['b'] or outer.get('axis')!='x'
                    or outer.get('unit')!=z['unit'] or not set(outer['refs']).intersection(r['refs'])):continue
            a,b=outer['endpoints']
            if a<left<right<b and isclose((right-left)*outer['mm'],(b-a)*z['mm'],rel_tol=.025):
                return True
    return False


def projected(book,pack):
    p=book.p
    if pack is None or p['attributes'].get('cabinet_profile')!='projecting':return
    require(snapshot_digest(pack)==p['source']['package'],'stale raster package')
    zones=p['boundaries']['measured']
    for key,d in p['dimensions'].items():
        if d.get('role')!='width' or d['status']!='confirmed' or not d.get('element'):continue
        owner=d['owner'];target=owner+'.depth'
        if target in p['dimensions'] or target.replace('.','_') not in p['pending']['unresolved']:continue
        matches=[(i,z) for i,z in enumerate(zones) if z.get('zone')==owner and z.get('axis')=='x'
            and z.get('unit')=='package_pixels' and z.get('mm')==d['mm']
            and set(d['refs'])&set(z['refs']) and plan_support(p,z)]
        if len(matches)!=1:continue
        i,z=matches[0];v=z['view']
        for image in pack['media']:
            if image['view']!=v:continue
            png=base64.b64decode(image['png'],validate=True)
            require(digest(png)==p['evidence']['images'][v],'wrong plan')
            with Image.open(io.BytesIO(png)) as im:
                gray=np.asarray(im.convert('L'))
            samples=[plan_depth(gray<t,z['endpoints'],d['mm']) for t in (175,205,230)]
            if not all(samples):continue
            low=min(r['low'] for r in samples);high=max(r['high'] for r in samples)
            split=max(r['low'] for r in samples)>min(r['high'] for r in samples)
            if split:
                # Require a stable opposite edge and a majority contour.
                # Preserve the alternative wall line in the range, not as a fact.
                if not any(max(xs)-min(xs)<=1 for xs in zip(*(s['edges'] for s in samples))):continue
                if sum(s['low']<=samples[1]['mm']<=s['high'] for s in samples)<2:continue
            sources=['dimensions/'+key,'boundaries/measured/'+str(i),'evidence/images/'+v]
            if p['views'][v]['projection']!='Top view':
                sources.extend(['views/'+v,'spatial/relations'])
            book.add(target,samples[1]['mm'],'alternate_wall_edges' if split else 'projected_rectangle_at_known_width',
                sources,
                stages=BG,unit='mm',band=('edge_scenarios' if split else 'pixel_resolution',low,high),
                alternatives=sorted({s['mm'] for s in samples if s['mm']!=samples[1]['mm']}) if split else (),
                detail=dict(assumes_equal_xy_scale=True,edge_samples=samples))


def dimensions(book):
    p=book.p
    for i,c in enumerate(p['boundaries']['comparisons']):
        if c.get('status')!='same_boundaries_conflict' or c.get('approved_mm') is not None:continue
        k=c['target'];d=p['dimensions'].get(k)
        if not d or d['status']!='boundary_review' or d['mm']!=c['plan_mm']:continue
        control=c['plan'].get('control',{})
        values=sorted(set(c['comparable_section_mm']+[c['plan_mm']]))
        if len(values)<2 or min(values)<=0:continue
        if c['better_supported']=='plan' and control.get('measured_span_agrees') and control.get('adjacent_scale_agrees'):
            book.add(k,c['plan_mm'],'plan_checked_against_adjacent_span',
                ['dimensions/'+k,f'boundaries/comparisons/{i}'],unit='mm',
                alternatives=[x for x in values if x!=c['plan_mm']],band=('same_endpoints',min(values),max(values)))
    for k,d in p['dimensions'].items():
        if d['origin']=='assumption' and d.get('reason') and k not in book.rows:
            book.add(k,d['mm'],'prior_nominal_estimate',['dimensions/'+k],unit='mm',stages=BG,
                     detail=dict(reason=d['reason']))
        if d['origin']!='geometry' or d['status']!='approximate':continue
        samples=d.get('observations',[])
        if not samples or not all(o.get('view') in p['views'] and o.get('scale_ref') in p['readings'] for o in samples):continue
        vals=[o['mm'] for o in samples]
        if min(vals)<=0 or not min(vals)<=d['mm']<=max(vals):continue
        band=('observed_spread',min(vals),max(vals)) if min(vals)<max(vals) else None
        book.add(k,d['mm'],'scaled_endpoints',['dimensions/'+k],unit='mm',band=band,
                 detail=dict(samples_mm=vals,not_a_tolerance=True))
    for i,z in enumerate(p['boundaries']['nested']):
        if z.get('status')!='nested' or z.get('offset_mm') is not None:continue
        if sum(q.get('outer')==z['outer'] for q in p['boundaries']['nested'])!=1:continue
        spans=[s for s in p['boundaries']['measured'] if s['view']==z['view'] and s['axis']=='x']
        matches=[[s for s in spans if s['zone']==z[k]] for k in ('inner','outer')]
        if any(len(items)!=1 for items in matches):continue
        (a,b),(l,r)=[items[0]['endpoints'] for items in matches]
        if not l<=a<b<=r or abs((a-l)-(r-b))>max(2,.02*(r-l)):continue
        free=z.get('residual_mm',0)
        if free>0 and isclose(z['outer_mm']-z['inner_mm'],free):
            book.add(z['inner']+'.offset_within.'+z['outer'],free/2,'center_in_clear_span',
                     [f'boundaries/nested/{i}','boundaries/measured'],unit='mm',band=('feasible_position',0,free))


def repeated_sizes(book):
    """Use only unbound, repeated envelope readings on separate, non-repeated projections."""
    p=book.p
    groups=defaultdict(list)
    for k,r in p['readings'].items():
        proposal=r['proposal'];eid=proposal['element'];el=p['elements'].get(eid)
        if not el or el['existence']!='confirmed' or el['scope'] not in ('make','review'):continue
        if el['possible_same_as'] or len(r['views'])!=1 or not r['source_mm'] or r['source_mm']<=0:continue
        if r['decision'].get('basis')=='overlap_equal_literal':continue
        if proposal['status'] not in ('usable','duplicate') or r['decision']['status'] not in ('unresolved','duplicate'):continue
        match=re.match(r'^(?:overall|total|общ\w*|כולל)\s+(?:run\s+)?(width|height|depth|ширин\w*|высот\w*|глубин\w*|רוחב|גובה|עומק)\b',
                       proposal['role'],re.I)
        if not match:continue
        axis=match[1].lower()
        if axis.startswith(('ширин','רוחב')):axis='width'
        if axis.startswith(('высот','גובה')):axis='height'
        if axis.startswith(('глубин','עומק')):axis='depth'
        view=r['views'][0]
        allowed={'width':{'Front elevation','Rear view','Top view','Section'},
                 'height':{'Front elevation','Rear view','Side view','Section'},
                 'depth':{'Top view','Side view','Section'}}
        if p['views'][view]['projection'] not in allowed[axis]:continue
        groups[eid,axis].append((k,r['source_mm'],view,proposal['status']))
    repeated={v for pair in p['repeats'] for v in pair['views'][1:]}
    for (eid,axis),rows in groups.items():
        if len({r[1] for r in rows})!=1 or not any(r[3]=='usable' for r in rows):continue
        if len({r[2] for r in rows}-repeated)<2:continue
        if any(d.get('element')==eid and axis in d['role'] for d in p['dimensions'].values()):continue
        book.add(eid+'.envelope.'+axis,rows[0][1],'same_owner_equal_envelope_in_separate_views',
                 ['readings/'+r[0] for r in rows]+['elements/'+eid],unit='mm',
                 detail=dict(views=sorted({r[2] for r in rows}),owner_unverified=True))


def scope(book):
    p=book.p
    for zone,row in p['relationships']['scope'].items():
        if not row.get('labels') or len(set(row.get('reasons',[])))<2:continue
        if row.get('status')=='unresolved' and {'local_wall_callout','dimension_and_plan_leader'}<=set(row['reasons']):
            book.add('scope.'+zone,'include','label_with_plan_leader',['relationships/scope/'+zone],
                alternatives=['exclude'],detail=dict(signals=row['reasons'],identity_unverified=True))
            continue
        if row.get('status')!='likely_included':continue
        book.add('scope.'+zone,'include','multiple_local_scope_signals',['relationships/scope/'+zone],
                 alternatives=['exclude'],detail=dict(signals=row['reasons']))
    for eid,el in p['elements'].items():
        # The label may establish a functional zone but not the appliance itself.
        if el['scope']!='review' or el['possible_same_as'] or el['existence']!='confirmed':continue
        if el['purpose']!='confirmed' or (el['proposal'] or {}).get('scope')!='make':continue
        refs=['elements/'+eid]
        if el['role'] in ('cold_storage_zone','dishwasher_zone'):
            book.add('scope.'+eid,'allow_for_appliance_only','appliance_label_not_supply',refs,
                     alternatives=['supply_appliance_separately'])
        elif el['role'] in ('storage','drawers','hanging','locked_storage','mobile_unit','shelving','cabinet','fronts','cladding'):
            parent=[k for k,q in p['elements'].items() if eid in q['evidence'].get('storage_columns',[])]
            if len(parent)>1 or (parent and p['elements'][parent[0]]['scope'] not in ('make','review')):continue
            if parent:refs.append('elements/'+parent[0])
            book.add('scope.'+eid,'part_of_parent' if parent else 'include_zone',
                'observable_function_in_proposed_scope',refs,alternatives=['context_only'],
                detail=dict(role=el['role'],parent=parent[0] if parent else None,creates_block=False))
    for zone,row in p['spatial']['zones'].items():
        path='spatial/zones/'+zone
        if (row.get('mounting')=='possibly_wall_hung' and row.get('base')=='open'
                and row.get('floor_clearance',{}).get('mm',0)>0):
            book.add(zone+'.mounting','wall_hung','open_base_above_floor',[path],stages=BG,
                     alternatives=['concealed_support'],detail=dict(clearance_mm=row['floor_clearance']['mm']))
        if row.get('kind')=='cladding_region' and row.get('label_refs') and len(row.get('boxes',[]))>1:
            boxes=sorted(row['boxes'])
            if all(a[2]<=b[0]+.1 and abs(a[1]-b[1])+abs(a[3]-b[3])<.2 for a,b in zip(boxes,boxes[1:])):
                book.add(zone+'.panel_layout','one_face_per_field','adjacent_labelled_fields',[path],
                    alternatives=['continuous_panel_with_joints'],detail=dict(fields=len(boxes),not_part_count=True))
    for owner,features in p['attributes']['features'].items():
        if not isinstance(features,dict):continue
        note=features.get('no_bottom',{})
        if note.get('status')=='observed' and note.get('refs'):
            book.add(owner+'.bottom','omit','local_exclusion_on_registered_zone',
                ['attributes/features/'+owner+'/no_bottom'],stages=BG,alternatives=['separate_support'])
    for eid,identity in p['pending']['unresolved_identity'].items():
        if identity.get('reason')=='check_shared_corner_before_counting':
            book.add('scope.'+eid,'no_extra_unit','avoid_counting_shared_corner_twice',
                     ['pending/unresolved_identity/'+eid],alternatives=['separate_unit'])


def opening(book,eid,ref):
    p=book.p
    zone=[k for k,r in p['spatial']['zones'].items() if r.get('claim')==eid and r.get('motion')=='hinged_likely']
    if len(zone)!=1:return
    el=p['elements'][eid]
    if el['scope']!='make':return
    parent=el.get('parent')
    parents=[(k,z) for k,z in p['spatial']['zones'].items() if parent and z.get('claim')==parent]
    if len(parents)!=1:return
    k,z=parents[0]
    symbols=[r['symbol'] for row in z.get('relative_rows',[]) for r in row['regions']
             if r.get('symbol') in ('left','right')]
    if len(symbols)<2:return
    refs=[ref,'spatial/zones/'+zone[0],'spatial/zones/'+k]
    conflicting=[]
    for i,(_,v,box,text) in enumerate(p['evidence']['labels']):
        if not re.search(r'דלת\s+הזזה|sliding\s+door|раздвижн\w*\s+двер',text,re.I):continue
        for oid in el['source_observations']:
            obs=p['observations'][oid]
            if obs['view']!=v or obs['unit']!='relative_1000':continue
            l,t,r,b=obs['box']
            if l<=(box[0]+box[2])/2<=r and t<=(box[1]+box[3])/2<=b:
                conflicting.append('evidence/labels/'+str(i));break
    book.add(eid+'.opening','hinged','registered_motion_symbols',refs+conflicting,
             alternatives=['sliding'] if conflicting else ['unspecified'],
             detail=dict(symbols=len(symbols),sliding_labels=len(conflicting),hardware_count=None))


def issues(book):
    p=book.p
    for i,q in enumerate(p['pending']['unresolved']):
        if not isinstance(q,dict):continue
        ref='pending/unresolved/'+str(i)
        kind=q.get('kind');eid=q.get('claim') or q.get('element')
        if kind=='opening_mechanism' and eid:opening(book,eid,ref)
        elif kind=='different_boundary_chains':
            book.add('edges.'+str(i),'keep_separate','distinct_reference_edges',[ref],stages=G,
                detail=dict(front_mm=q['front_mm'],back_mm=q['back_mm']))
        elif kind in ('vertical_balance','wall_interval_balance') and q.get('mm'):
            book.add('balance.'+str(i),'unallocated','preserve_measured_intervals',[ref],stages=G,
                detail=dict(residual_mm=q['mm'],axis=kind,distribute=False))
        elif kind=='width_endpoints' and q.get('side_strip') and q.get('status')=='boundary_review':
            extra=q['side_strip_mm']
            if extra>0 and abs(q['plan_mm']+extra-q['full_extent_mm'])<=1:
                book.add('adjacent_strip.'+str(i),'outside_body','separate_contiguous_geometry',[ref],
                    alternatives=['include_separate_strip'],detail=dict(body_mm=q['plan_mm'],
                    optional_mm=extra,including_strip_mm=q['full_extent_mm'],scaled_front_mm=q['elevation_scale_mm']))
        elif kind=='adjacent_outline_owner':
            book.add('adjacent.'+q['ref'],'separate_reference','unowned_neighbouring_outline',[ref],
                alternatives=['attribute_after_owner_check'],detail=dict(unassigned_mm=q['mm']))
        elif kind in ('supply','worktop_supply'):
            claim=eid or kind.removesuffix('_supply')
            book.add(claim+'.supply','exclude_supply_allow_interface','supplier_not_established',[ref],
                     alternatives=['include_supply'],stages=BG)
        elif kind=='equipment_quantity_and_supply' and eid:
            el=p['elements'][eid];role=el['role']
            track=p['attributes']['features'].get(role,{}).get('track',{})
            if el['scope']!='make' or track.get('status')!='observed':continue
            views={v for r,v,b,t in p['evidence']['labels'] if r in track.get('refs',[])}
            if not views:continue
            # Alternative scenarios, never a measured upper bound on quantity.
            book.add(eid+'.supply_count',1,'shared_mobile_equipment_scenarios',
                [ref,'elements/'+eid,'attributes/features/'+role+'/track'],unit='count',stages=BG,
                band=('supply_scenarios',0,len(views)),detail=dict(external=0,shared=1,per_view=len(views)))


def missing_depth(book):
    # Use the existing estimate policy only for an observed hanging wardrobe
    # with a repeated envelope. Not for appliance niches or shallow wall boxes.
    p=book.p
    for eid,el in p['elements'].items():
        cols=el['evidence'].get('storage_columns',[])
        if not cols or el['role']!='storage' or 'scope.'+eid not in book.rows:continue
        if not all(eid+'.envelope.'+axis in book.rows for axis in ('width','height')):continue
        if not any(p['elements'][c]['role']=='hanging' and p['elements'][c]['scope'] in ('review','make')
                   for c in cols):continue
        if any('depth' in k or 'depth' in d['role'] for k,d in p['dimensions'].items()):continue
        if any(re.search(r'depth|עומק|глубин',r['proposal']['role'],re.I) for r in p['readings'].values()):continue
        if any(d['axis']=='depth' for d in el['declared']):continue
        notes=p['evidence']['sheet_text']+[t for _,_,_,t in p['evidence']['labels']]
        if any(re.search(r'depth|עומק|глубин|[х×x]\s*Г\s*\d',s,re.I) for s in notes):continue
        from use_cases.estimation_object_to_estimate import _DEFAULT_DIMENSIONS_MM
        mm,rule=_DEFAULT_DIMENSIONS_MM['depth']
        book.add(eid+'.envelope.depth',mm,'existing_cabinet_estimate_policy',
                 ['elements/'+k for k in [eid]+cols],unit='mm',stages=BG,detail=dict(policy=rule))


def counts(book):
    p=book.p
    # No panel, opening or repeated symbol is itself a production quantity.
    for role,features in p['attributes']['features'].items():
        if not isinstance(features,dict) or 'front_regions' not in features:continue
        ids=[k for k,v in p['elements'].items() if v['scope']=='make' and v['role']==role
             and not v['possible_same_as']]
        if len(ids)!=1 or not role.startswith('drawers.'):continue
        rows=sorted(features['front_regions'],key=lambda b:b[1])
        if len(rows)<2 or any(b[2]<=b[0] or b[3]<=b[1] for b in rows):continue
        if not all(a[3]<=b[1] and abs(a[0]-b[0])+abs(a[2]-b[2])<.05*(a[2]-a[0])
                   for a,b in zip(rows,rows[1:])):continue
        book.add(ids[0]+'.visible_drawers',len(rows),'one_drawer_per_aligned_face',
            ['elements/'+ids[0],'attributes/features/'+role+'/front_regions'],unit='count',
            detail=dict(excludes_internal_drawers=True,not_hardware_count=True))
    # Use plural only for a lower estimate, never to infer a maximum or override a number.
    for i,missing in enumerate(p['pending']['counts']):
        if not isinstance(missing,str) or not missing.endswith('shelf_count'):continue
        matches=[]
        for eid,el in p['elements'].items():
            if el['scope']!='make' or el['possible_same_as']:continue
            captions={c['ref'] for c in el['evidence'].get('captions',[])}
            origin=el['evidence'].get('origin')
            if isinstance(origin,dict):captions.update(origin.get('refs',[]))
            lines=[(j,t) for j,(ref,_,_,t) in enumerate(p['evidence']['labels']) if ref in captions]
            if not lines or any(re.search(r'\d',t) for _,t in lines):continue
            for j,t in lines:
                if re.search(r'\bshelves\b|מדפי(?:ם|\s)|\bполки\b',t,re.I):
                    matches.append((eid,j))
        if len({k for k,j in matches})==1 and len(p['pending']['counts'])==1:
            eid=matches[0][0]
            book.add(eid+'.shelf_count',2,'plural_minimum_for_estimate',
               [f'pending/counts/{i}','elements/'+eid]+[f'evidence/labels/{j}' for _,j in matches],
               unit='count',stages=BG,detail=dict(upper_bound=None,exact_count=False))


def pending_choices(book):
    """Explicit scope and measurement choices. Never turn an unsupported number into a cut size."""
    p=book.p
    for i,issue in enumerate(p['pending']['unresolved']):
        ref='pending/unresolved/'+str(i)
        if issue=='rail_owner':
            book.add('rail.supply','exclude_from_item','unassigned_accessory',[ref],stages=BG,
                     alternatives=['include_once_after_owner_check'])
        elif isinstance(issue,dict) and issue.get('kind')=='ambiguous_wall_registration':
            book.add('wall.registration','separate_projections','no_unique_transform',[ref],
                     alternatives=['combine_after_alignment'],detail=dict(add_view_quantities=False))
        elif isinstance(issue,dict) and issue.get('kind')=='mitre_ownership':
            book.add('joint.'+str(i),'detail_only','unassigned_joint',[ref],stages=BG,
                     alternatives=['add_separate_return'])
    for k,d in p['dimensions'].items():
        if d['status']=='owner_pending' and d['role']=='clearance':
            book.add(k+'.allocation','installation_allowance','unassigned_gap',['dimensions/'+k],
                     stages=BG,alternatives=['deduct_from_identified_part'],
                     detail=dict(mm=d['mm'],subtract_from_parts=False))
    for k in p['pending']['readings']:
        row=p['readings'][k];decision=row['decision']
        if decision['status']!='conflicting':continue
        owner=decision.get('owner')
        if decision.get('role')=='drawn_shelf_section' and owner:
            roots={eid for eid,v in p['elements'].items() if v['role']==owner and v['scope']=='make'}
            thickness=[(key,d) for key,d in p['dimensions'].items() if d['role']=='thickness'
                       and d['status']=='confirmed' and d['element'] and
                       p['elements'][d['element']]['parent'] in roots and
                       'shel' in (p['elements'][d['element']]['role'] or '')]
            if len(thickness)==1:
                key,d=thickness[0]
                book.add('reading.'+k,'use_material_callout','conflicting_section_and_material_units',
                         ['readings/'+k,'dimensions/'+key],stages=BG,
                         alternatives=['distinct_section_detail'],
                         detail=dict(use_mm=d['mm'],do_not_add_mm=row['source_mm']))
                continue
        book.add('reading.'+k,'exclude_from_sum','competing_boundary_readings',['readings/'+k],
                 alternatives=['separate_interval'],stages=G)
    for eid in p['pending']['claims']:
        el=p['elements'][eid];key='scope.'+eid
        if key in book.rows or el['scope'] not in ('review','uncertain'):continue
        if el['possible_same_as']:
            book.add(key,'no_extra_unit','unresolved_identity',['elements/'+eid],
                     alternatives=['separate_unit'],detail=dict(peers=el['possible_same_as']))
    # Even a fully unresolved set of readings must have an explicit counting policy.
    if not book.rows and any(p['pending'].values()):
        refs=['pending/'+k for k,v in p['pending'].items() if v]
        book.add('scope.unverified','confirmed_scope_only','no_supported_additional_quantity',refs,
                 alternatives=['include_proposed_scope'],detail=dict(count_pending_as_extra=False,
                    assume_zero_size=False,carry_pending_evidence=True))


def resolve(packet,package=None):
    book=Book(packet)
    dimensions(book)
    repeated_sizes(book)
    projected(book,package)
    scope(book)
    counts(book)
    issues(book)
    missing_depth(book)
    for key,choice in packet['attributes']['features'].get('drawing_links',{}).get('choices',{}).items():
        refs=['attributes/features/drawing_links/choices/'+key]
        for ref in choice['refs']:
            refs.append('evidence/sheet_text/'+ref[6:] if ref.startswith('sheet.') else 'readings/'+ref)
        book.add(key,choice['working'],choice['basis'],refs,unit=choice['unit'],detail=choice['details'])
    pending_choices(book)
    validate(dict(packet,assumptions=book.rows))
    return book.rows
