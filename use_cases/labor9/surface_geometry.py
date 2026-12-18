"""Read-only, upright raster evidence. Coordinates in the original in-package PNGs."""
from itertools import combinations
import numpy as np
from .local_marks import pixels,rings

def intervals(mask):
    edges=np.flatnonzero(np.diff(np.r_[False,mask,False]))
    return [(int(a),int(b-1)) for a,b in zip(edges[::2],edges[1::2])]

def rect(box,image):
    h,w=image.shape
    return [round(k*z/1000) for k,z in zip(box,[w,h,w,h])]

def anchored_face(ink,label):
    # Look for four connected sides around a local callout, not a model box.
    l,t,r,b=label
    cy=(t+b)//2
    minimum=max(2*(b-t),r-l)
    if cy<minimum or cy+minimum>=len(ink):return
    spans=[]
    for x0,x1 in intervals(ink[cy-minimum:cy+minimum].mean(0)>.97):
        x=(x0+x1)//2
        for top,bot in intervals(ink[:,x]):
            if top<t and bot>b and bot-top>=2*minimum:spans.append((x,top,bot))
    candidates=[]
    for (x,y,z),(u,v,w) in combinations(spans,2):
        if not x<l<r<u or abs(y-v)+abs(z-w)>max(6,.03*(z-y)):continue
        if all(ink[max(0,j-2):j+3,x:u].any(0).mean()>.95 for j in [y,z]):
            candidates.append([x,y,u,z])
    if candidates:return min(candidates,key=lambda q:(q[2]-q[0])*(q[3]-q[1]))

def side_tips(ink,box,*,allow_occlusion=False):
    x,y,r,b=box
    out=[]
    for edge in (x,r):
        ys=np.arange(y+5,b-4)
        xs=np.full_like(ys,edge)
        found=np.zeros(len(ys),bool)
        for rad in range(3,8):
            found |= rings(ink,xs,ys,rad,leader_tip=allow_occlusion)
        out.append([(edge,(a+c)//2+y+5) for a,c in intervals(found)])
    return out

def leader(ink,label,box):
    # Require two separate traces from a shared root to detected side markers.
    l,t,r,b=label
    height=max(5,b-t)
    if r<box[0]:start,side=r,1
    elif l>box[2]:start,side=l,-1
    else:return
    tips=side_tips(ink,box)
    partial=not all(tips)
    if partial and any(tips):
        extra=side_tips(ink,box,allow_occlusion=True)
        tips=[a or b for a,b in zip(tips,extra)]
    if not all(tips):return
    yy,xx=np.mgrid[max(0,t-height):min(len(ink),b+2*height),max(0,start-height):min(ink.shape[1],start+height+1)]
    valid=ink[yy,xx]&((xx-start)*side>=0)
    roots=np.column_stack((xx[valid],yy[valid]))
    if not len(roots):return
    def support(tip):
        lengths=np.linalg.norm(roots-np.array(tip),axis=1)
        n=max(16,int(max(lengths)))
        pts=np.rint(roots[:,None,:]+(np.array(tip)-roots)[:,None,:]*np.linspace(.04,.96,n)[None,:,None]).astype(int)
        x,y=pts[:,:,0],pts[:,:,1]
        line=ink[y,x].astype(float)
        for shift in [-1,1]:
            line=np.maximum(line,.78*ink[np.clip(y+shift,0,len(ink)-1),x])
        return line.mean(1)
    winners=[]
    for a in tips[0]:
        for c in tips[1]:
            if abs(a[1]-c[1])>.12*(box[3]-box[1]):continue
            quality=np.minimum(support(a),support(c))
            i=int(quality.argmax())
            if quality[i]<(.93 if partial else .86):continue
            root=roots[i]
            u,v=a-root,c-root
            if abs(u[0]*v[1]-u[1]*v[0])<.12*np.linalg.norm(u)*np.linalg.norm(v):continue
            winners.append(dict(root=root.tolist(),tips=[list(a),list(c)],support=round(float(quality[i]),3)))
    if len(winners)==1:return winners[0]

def profile(ink,left,right):
    # Require paired wall returns, continuous side edges AND a double front.
    # A dimension line or a single flat rectangle alone must not be sufficient.
    width=right-left
    margin=max(3,round(width*.035))
    wing=round(width*.18)
    if left<wing or right+wing>=ink.shape[1]:return
    sides=[]
    for x in [left,right]:
        columns=[]
        for col in range(x-margin,x+margin+1):
            columns.extend((col,a,b) for a,b in intervals(ink[:,col]) if .08*width<b-a<width)
        sides.append(columns)
    results=set()
    for x,t,b in sides[0]:
        for u,v,w in sides[1]:
            if abs(t-v)>margin or abs(b-w)>margin:continue
            for base,front in [((t+v)//2,(b+w)//2),((b+w)//2,(t+v)//2)]:
                rows=range(max(0,base-margin),min(len(ink),base+margin+1))
                returns=[y for y in rows if ink[y,left-wing:left-margin].mean()>.9 and ink[y,right+margin:right+wing].mean()>.9 and ink[y,left+margin:right-margin].mean()<.85]
                if not returns:continue
                rows=range(max(0,front-2*margin),min(len(ink),front+2*margin+1))
                bands=[y for y in rows if ink[y,left+2*margin:right-2*margin].mean()>.94
                       and ink[y,left-wing:left-2*margin].mean()<.6 and ink[y,right+2*margin:right+wing].mean()<.6]
                if len(bands)<2 or max(bands)-min(bands)<3:continue
                wall=max(returns) if base<front else min(returns)
                nose=max(bands) if base<front else min(bands)
                if abs(wall-nose)>.08*width:results.add((wall,nose))
    if not results or len({y>x for x,y in results})!=1:return
    if any(max(z)-min(z)>2*margin for z in zip(*results)):return
    wall,nose=sorted(results)[len(results)//2]
    return dict(wall=wall,front=nose,left=left,right=right,wing=wing)

def detect_profiles(ink,marks,view):
    found=[]
    spans=[(mid,m) for mid,m in marks.items() if m['view']==view and m.get('axis')=='x']
    for (id1,a),(id2,b) in combinations(spans,2):
        if a['start']>b['start']:a,b,id1,id2=b,a,id2,id1
        if not a['start']<b['start']<b['end']<a['end']:continue
        shape=profile(ink,b['start'],b['end'])
        if shape:found.append(dict(view=view,outer=id1,inner=id2,**shape))
    return found

def shared_cross(ink,label_boxes):
    if not label_boxes:return
    h,w=ink.shape
    centres=[((a+c)//2,(b+d)//2) for a,b,c,d in label_boxes]
    xs=[(a+b)//2 for a,b in intervals(ink.mean(0)>.43)]
    # Test full multi-bay rectangles. Isolated X symbols are not scope evidence.
    for left,right in combinations(xs,2):
        if right-left<w*.16 or not any(left<x<right for x in xs):continue
        inside=[y for x,y in centres if left<x<right]
        if not inside:continue
        cuts=intervals(ink[:,left:right].mean(1)>.95)
        for (_,top),(bottom,_) in combinations(cuts,2):
            if bottom-top<.28*h or not top<min(inside)<=max(inside)<bottom:continue
            sides=ink[top:bottom,[left,right]]
            if min(sides.mean(0))<.84:continue
            yy=np.arange(top+3,bottom-2)
            offset=np.rint((right-left)*(yy-top)/(bottom-top)).astype(int)
            def coverage(x):
                return float(ink[yy[:,None],np.clip(x[:,None]+np.arange(-1,2),0,w-1)].any(1).mean())
            if all(coverage(x)>.42 and coverage(x)-max(coverage(x-7),coverage(x+7))>.23 for x in (left+offset,right-offset)):
                return [left,top,right,bottom]
