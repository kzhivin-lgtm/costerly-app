"""Additional source contours for periodically dashed CAD boundaries.

Keep the original vectors/faces unchanged. Pen weight groups evidence, never
admits or drops geometry. Only a repeated dash/gap pattern authorizes bridges.
"""
from collections import defaultdict
from math import dist
from statistics import median


def hidden_contours(lines):
    fragments=[]
    for a,b,width,color,path in lines:
        if color != (0.,0.,0.) or a == b:
            continue
        style=(round(width,5),color)
        if fragments and fragments[-1]['path']==path and fragments[-1]['style']==style and dist(fragments[-1]['points'][-1],a)<.05:
            fragments[-1]['points'].append(b)
        else:
            fragments.append({'path':path,'style':style,'points':[a,b]})
    aligned=defaultdict(list)
    for f in fragments:
        a,b=f['points'][0],f['points'][-1]
        for axis in (0,1):
            if all(abs(p[1-axis]-a[1-axis])<.3 for p in f['points']):
                lo,hi=sorted((a[axis],b[axis]))
                if hi-lo>1:
                    aligned[f['style'],axis,round(a[1-axis]*2)/2].append((lo,hi,f['path']))
    patterns=[]
    for (style,axis,across),rows in aligned.items():
        typical=median(b-a for a,b,_ in rows)
        rows=sorted(r for r in rows if .5*typical<=r[1]-r[0]<=1.5*typical)
        runs=[]
        for left,right in zip(rows,rows[1:]):
            gap=right[0]-left[1]
            if gap>1 and .15*typical<gap<1.5*typical:
                runs.append((gap,left[2],right[2]))
        if len(runs)<3:
            continue
        gap=median(r[0] for r in runs)
        consistent=[r for r in runs if abs(r[0]-gap)<=max(.75,.12*gap)]
        if len(consistent)>=3:
            patterns.append((style,min(min(a,b) for _,a,b in consistent)-1,
                             max(max(a,b) for _,a,b in consistent)+1,gap))
    # Adjacent source ranges with the same dash style describe supporting
    # boundaries of the same source drawing entity, including its curved end.
    merged=[]
    for style,lo,hi,gap in sorted(patterns,key=lambda r:(r[0],r[1])):
        if merged and style==merged[-1][0] and lo<=merged[-1][2]+1 and abs(gap/merged[-1][3]-1)<.12:
            merged[-1]=(style,merged[-1][1],max(hi,merged[-1][2]),(gap+merged[-1][3])/2)
        else:
            merged.append((style,lo,hi,gap))
    result=[]
    from tools.estimation_native_islands import planar_faces, bounds
    from tools.estimation_worktop_geometry import _outline
    for style,lo,hi,gap in merged:
        selected=[f for f in fragments if f['style']==style and lo<=f['path']<=hi]
        # A short terminal side may contain too few dashes to establish its
        # own pattern. Complete only consecutive nearby source fragments of
        # the already established style, never a whole-view geometric wrap.
        for f in fragments:
            if f['path']<=hi:
                continue
            if f['path']!=hi+1 or f['style']!=style:
                break
            if min((dist(p,q) for p in (f['points'][0],f['points'][-1])
                    for old in selected for q in (old['points'][0],old['points'][-1])),default=gap*2)>1.25*gap:
                break
            selected.append(f);hi=f['path']
        segments=[(a,b) for f in selected for a,b in zip(f['points'],f['points'][1:])]
        ends=[]
        for f in selected:
            for point,neighbor in ((f['points'][0],f['points'][1]),(f['points'][-1],f['points'][-2])):
                length=dist(point,neighbor)
                ends.append((point,((point[0]-neighbor[0])/length,(point[1]-neighbor[1])/length)))
        cells=defaultdict(list)
        for i,(point,direction) in enumerate(ends):
            cells[int(point[0]//gap),int(point[1]//gap)].append(i)
        bridges=[]
        for i,(a,da) in enumerate(ends):
            x,y=int(a[0]//gap),int(a[1]//gap)
            for dx in (-2,-1,0,1,2):
                for dy in (-2,-1,0,1,2):
                    for j in cells.get((x+dx,y+dy),()):
                        if j<=i:
                            continue
                        b,db=ends[j];length=dist(a,b)
                        if not .75*gap<=length<=1.25*gap:
                            continue
                        direction=((b[0]-a[0])/length,(b[1]-a[1])/length)
                        if sum(da[k]*direction[k] for k in (0,1))>.85 and sum(db[k]*direction[k] for k in (0,1))<-.85:
                            bridges.append((a,b))
        if len(bridges)<3:
            continue
        faces=[{'polygon':polygon,'bbox':bounds(polygon)} for area,polygon in planar_faces([*segments,*bridges],.75) if area>=500]
        if not faces:
            continue
        frame=bounds([p for face in faces for p in face['polygon']])
        polygon=_outline(faces,min(frame[2]-frame[0],frame[3]-frame[1]))
        if polygon:
            result.append({'id':f'H{len(result)+1:02d}','polygon':polygon,'bbox':bounds(polygon),
                'area':abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(polygon,polygon[1:]+polygon[:1])))/2,
                'geometry_basis':'native_periodic_hidden_boundary','source_path_ids':sorted({f['path'] for f in selected}),
                'bridge_count':len(bridges),'dash_gap_px':round(gap,3)})
    return result
