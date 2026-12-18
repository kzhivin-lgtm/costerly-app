"""Offline evidence inspection. Assumes the saved views are upright. Never infers a production size."""
import base64, io
from PIL import Image
import numpy as np

def pixels(blob):
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(blob))).convert('L')) < 236

def rings(ink,x,y,r,*,leader_tip=False):
    # Compare ink at the circumference with an inner and outer band.
    theta=np.arange(24)*np.pi/12
    a,b=np.cos(theta),np.sin(theta)
    def sample(rad):
        xx=np.rint(x[:,None]+a*rad).astype(int).clip(0,ink.shape[1]-1)
        yy=np.rint(y[:,None]+b*rad).astype(int).clip(0,ink.shape[0]-1)
        return ink[yy,xx]
    edge=(sample(r-.4)|sample(r+.4)).mean(axis=1)
    core=sample(.56*r).mean(axis=1);outer=sample(r*1.6).mean(axis=1)
    # A leader crosses the centre of a side marker. Require a clean outer
    # band and a second independent trace before accepting an occluded ring.
    return (edge>=.84)&(((core<.5)&(outer<.55))|(leader_tip&(core<.6)&(outer<.3)))

def round_token(ink,box):
    l,t,r,b=box
    if not 0.65 <= (r-l)/max(1,b-t) <= 1.55:return False
    size=min(r-l,b-t)
    y,x=np.mgrid[t:b+1,l:r+1]
    return any(rings(ink,x.ravel(),y.ravel(),radius).any() for radius in range(max(3,round(.4*size)),round(.74*size)+1))

def triangle(ink,box):
    # Paired slant edges converge to the centre of a level mark beside a horizontal edge.
    l,t,r,b=box
    height=b-t
    if height<6 or r-l<height:return False
    for plane,ref in [(ink,t),(ink[::-1],len(ink)-b)]:
        for h in range(max(5,round(.45*height)),round(.85*height)+1):
            tolerance=round(height*.65)
            c=(l+r)//2
            for j in range(max(0,ref-tolerance-h),min(ref+tolerance+1-h,len(plane)-h)):
                if not plane[j+h,c] or not plane[j,c-tolerance:c+tolerance+1].any():continue
                y=np.arange(1,h)
                for cx in range(c-tolerance,c+tolerance+1):
                    if cx<2*h or cx>=plane.shape[1]-2*h or plane[j+h//2,cx-1:cx+2].any():continue
                    if not plane[j,cx-1:cx+2].any():continue
                    for half in range(round(h*1.25),round(h*1.85)+1):
                        if plane[j+h,cx-half:cx+half+1].mean()<.9:continue
                        delta=np.rint(half*y/h).astype(int)
                        if all(plane[j+y[:,None],cx+sign*delta[:,None]+np.arange(-1,2)].any(axis=1).mean()>=.85 for sign in (-1,1)):
                            return True
    return False

def spans(ink,box,axis):
    # Only report intervals with a line AND a pair of circular endpoint markers.
    plane=ink.T if axis else ink
    l,t,r,b=box[axis],box[1-axis],box[axis+2],box[3-axis]
    centre=(l+r)/2
    digit=b-t
    if digit<5 or r-l<digit*.75:return []
    top=max(0,round(t-digit*1.3))
    bottom=min(len(plane),round(b+digit*1.3))
    crop=plane[top:bottom]
    y,x=np.nonzero(np.diff(np.pad(crop.astype(np.int8),((0,0),(1,1))),axis=1))
    output=[]
    for (j,a),(_,z) in zip(zip(y[::2],x[::2]),zip(y[1::2],x[1::2])):
        if z-a<max(35,2*digit) or not a<centre<z or t+1<j+top<b-1:continue
        j=int(j+top)
        # Search on the line, allowing subpixel drawing and raster rounding.
        xx=np.arange(max(0,a-1),min(plane.shape[1],z+1))
        yy=np.full_like(xx,j)
        possible=np.zeros_like(xx,dtype=bool)
        for radius in range(max(3,round(.15*digit)),min(12,round(.31*digit))+1):
            possible |= rings(plane,xx,yy,radius)
        hits=xx[possible]
        if not len(hits):continue
        ticks=[round(float(g.mean())) for g in np.split(hits,np.where(np.diff(hits)>2)[0]+1)]
        for start,end in zip(ticks,ticks[1:]):
            if end-start>max(30,1.5*(r-l)) and abs(centre-(start+end)/2)<.1*(end-start):
                output.append(dict(axis='xy'[axis],start=start,end=end,line=j))
    return output

def inspect_package(pack):
    views={v['view']:v['projection_hint'] for v in pack['evidence']['views']}
    frames={m['view']:pixels(m['png']) for m in pack['media']}
    info={}
    for mid,ids,raw,mm,box,_ in pack['evidence']['readings']:
        if len(ids)!=1 or ids[0] not in frames:continue
        view=ids[0]
        image=frames[view]
        h,w=image.shape
        rect=[round(n*size/1000) for n,size in zip(box,[w,h,w,h])]
        if not (0<=rect[0]<rect[2]<=w and 0<=rect[1]<rect[3]<=h):continue
        record=dict(view=view,projection=views[view],width=w,height=h)
        if views[view]=='elevation' and triangle(image,rect):record['level']=True
        if len(str(raw))==1 and round_token(image,rect):record['circle']=True
        found=spans(image,rect,0)+spans(image,rect,1)
        if len(found)==1:record.update(found[0])
        info[mid]=record
    return info
