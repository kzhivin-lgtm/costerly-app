"""Independent anchors for the offline Understanding experiment. No accepted answers or model IDs."""
from collections import defaultdict
from itertools import combinations
import re
import numpy as np
from .local_marks import pixels, rings, inspect_package
from .surface_geometry import intervals, rect
from .surface_checks import inspect, has
from .consistency import literals

def one(values):
    rows=list(values)
    return rows[0] if len(rows)==1 else None

def swing(ink,span):
    """Find one quarter circle with a drawn radius between the measured jambs."""
    h,w=ink.shape
    a,b=span['start'],span['end']
    width=b-a
    tol=round(.09*width)
    theta=np.linspace(.08,1.49,100)
    candidates=[]
    for edge,sign in [(a,1),(b,-1)]:
        for x in range(max(0,edge-tol),min(w,edge+tol+1)):
            for top,bottom in intervals(ink[:,x]):
                if bottom-top<.78*width:continue
                for end,dy in [(bottom,1),(top,-1)]:
                    # Locate a drawn horizontal jamb to choose a hinge height.
                    for y in range(max(0,end-dy*width-tol*2),min(h,end-dy*width+2*tol+1)):
                        radius=abs(end-y)
                        opposite=x+sign*radius
                        if not (top<=y<=bottom and abs(opposite-(a if sign<0 else b))<tol and abs(y-span['line'])<.6*width):continue
                        if not 0<=opposite<w:continue
                        start,endx=sorted((opposite,x))
                        if ink[y,start:endx].mean()<.46:continue
                        xx=np.rint(x+sign*radius*np.cos(theta)).astype(int)
                        yy=np.rint(y+dy*radius*np.sin(theta)).astype(int)
                        if yy.min()<1 or yy.max()+1>=h:continue
                        hits=ink[yy[:,None]+np.arange(-1,2),xx[:,None]].any(axis=1)
                        if hits.mean()>=.88 and all(part.mean()>.7 for part in np.array_split(hits,4)):
                            candidates.append((float(hits.mean()),x,y,sign,dy,radius))
    if len({c[3:5] for c in candidates})==1:
        _,x,y,s,d,r=max(candidates)
        return dict(hinge=[x,y],closed=[x+s*r,y],opened=[x,y+d*r])

def vertical_witness(ink,box,token):
    l,t,r,b=box
    a,y,c,z=token
    if not(l<=a<c<=r and t<y<z<b and z-y>c-a):return False
    # A vertical dimension with circular end markers at both extremes.
    cols=np.arange(l,r+1)
    mask=ink[t:b,l:r+1].mean(0)>.94
    for row in (t,b):
        ok=np.zeros(len(cols),bool)
        for radius in range(3,8):
            ok |= rings(ink,cols,np.full_like(cols,row),radius)
        mask &=ok
    return bool(np.any(mask & (np.abs(cols-(a+c)/2)<2*(z-y))))

def physical_evidence(pack,*,marks=None,shapes=None):
    ev=pack['evidence']
    if marks is None:marks=inspect_package(pack)
    if shapes is None:shapes=inspect(pack,marks)
    images={m['view']:pixels(m['png']) for m in pack['media']}
    labels={k:(v,rect(q,images[v]),s) for k,v,q,s in ev['labels']}
    boxes={k:rect(q,images[vs[0]]) for k,vs,_,_,q,_ in ev['readings'] if len(vs)==1}
    plan={k:z for k,z in marks.items() if z['projection']=='plan_view' and z.get('axis')=='x'}
    def captions(view,pattern):
        return [(k,q) for k,(v,q,s) in labels.items() if view==v and re.search(pattern,s,re.I)]
    doors=[]
    for k,s in plan.items():
        v=s['view']
        refs=[i for i,q in captions(v,r'דלת\s+כניסה|entry door|entrance door|входная дверь')
              if s['start']<(q[0]+q[2])/2<s['end']]
        if not refs:continue
        arc=swing(images[v],s)
        if arc:doors.append(dict(view=v,refs=refs,mark=k,**arc))
    door=one(doors)
    face=one(shapes['faces'])
    profile=one(shapes['profiles'])
    walls={}
    levels=[]
    heights=[]
    offsets=[]
    mirror=[]
    bronze=[]
    if face:
        l,t,r,b=face['box']
        v=face['view']
        for i,(view,q,s) in labels.items():
            if view==v and l<=(q[0]+q[2])/2<=r and t<=(q[1]+q[3])/2<=b:
                if has('mirror',s):mirror.append(i)
                if re.search('ברונזה|bronze|бронз',s,re.I):bronze.append(i)
        for k,m in marks.items():
            if m['view']!=v:continue
            q=boxes[k]
            if vertical_witness(images[v],face['box'],q):heights.append(k)
            if m.get('level') and l<(q[0]+q[2])/2<r and abs(b-q[1])<=q[3]-q[1]:
                offsets.append(k)
    for k,z in marks.items():
        if not z.get('level') or k in offsets:continue
        q=boxes[k]
        # Aligned level symbols need wall-finish labels at their own position.
        refs=[i for i,bb in captions(z['view'],r'חיפוי קיר|wall cladding|облицовка стен')
              if 0<bb[0]-q[2]<z['width']*.22 and 0<bb[1]-q[1]<z['height']*.15]
        if refs:levels.append((k,refs))
    levels=[(k,refs) for k,refs in levels if any(other!=k and marks[k]['view']==marks[other]['view'] and
        abs(boxes[other][0]-boxes[k][0])<=max(3,boxes[k][2]-boxes[k][0]) for other,_ in levels)]
    for k,s in plan.items():
        if any(d['mark']==k for d in doors):continue
        refs=[i for i,q in captions(s['view'],r'חיפוי קיר|wall cladding|облицовка стен') if s['start']<(q[0]+q[2])/2<s['end']]
        if refs and not(profile and k in (profile['inner'],profile['outer'])):walls[k]=refs
    gap=defaultdict(list)
    for i,(view,q,s) in labels.items():
        if re.search(r'מרצפה|from (?:the )?floor|от пола',s,re.I):
            for length,_ in literals(s):gap[float(length)].append(i)
    cross=one(shapes['crosses'])
    sheet=shapes['sheet']
    kitchen_refs=[]
    if cross:
        x,y,a,b=cross['box']
        kitchen_refs=[i for i,(v,q,s) in labels.items() if v==cross['view'] and has('kitchen',s)
                      and x<(q[0]+q[2])/2<a and y<(q[1]+q[3])/2<b]
    separate=bool(kitchen_refs and has('cladding',sheet['title']) and has('kitchen',sheet['finish'])
                  and not has('kitchen',sheet['title']+' '+sheet['notes']))
    anchor=None
    if profile and face:
        pv=profile['view']
        anchor=one(i for i,(v,q,s) in labels.items() if v==pv and has('cabinet',s)
                   and profile['left']<(q[0]+q[2])/2<profile['right'])
    return dict(marks=marks,shapes=shapes,boxes=boxes,door=door,wall_refs=walls,levels=levels,heights=heights,
        offsets=offsets,face=face,profile=profile,plan_cabinet=anchor,mirror=mirror,bronze=bronze,
        separate=separate,kitchen_refs=kitchen_refs,gaps=dict(gap))
