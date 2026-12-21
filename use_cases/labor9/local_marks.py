"""Offline evidence inspection. Assumes the saved views are upright. Never infers a production size."""
import base64, io
from functools import lru_cache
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
    # Use exact row sums to reject short bases before sampling both slopes.
    # Work only in the marker's neighbourhood, including the widest possible arms.
    tolerance=round(height*.65)
    c=(l+r)//2
    for plane,ref in [(ink,t),(ink[::-1],len(ink)-b)]:
        bar_sums = {}
        # One pixel tolerance on either side, including both arm samples.
        top = max(0,ref-tolerance-round(.85*height))
        roi = plane[top:ref+tolerance+1]
        broad = roi[:,:-2] | roi[:,1:-1] | roi[:,2:]
        for h in range(max(5,round(.45*height)),round(.85*height)+1):
            lo,hi=max(2*h,c-tolerance),min(plane.shape[1]-2*h,c+tolerance+1)
            if lo>=hi:continue
            halves=np.arange(round(h*1.25),round(h*1.85)+1)
            y=np.arange(1,h)
            for j in range(max(0,ref-tolerance-h),min(ref+tolerance+1-h,len(plane)-h)):
                if not plane[j+h,c] or not plane[j,c-tolerance:c+tolerance+1].any():continue
                row=j-top
                centres=np.flatnonzero(broad[row,lo-1:hi-1] & ~broad[row+h//2,lo-1:hi-1]) + lo
                if not len(centres):continue
                if j+h not in bar_sums:
                    bar_sums[j+h]=np.r_[0,plane[j+h].cumsum(dtype=np.int32)]
                prefix=bar_sums[j+h]
                counts=prefix[centres[:,None]+halves+1]-prefix[centres[:,None]-halves]
                rows,cols=np.nonzero(10*counts >= 9*(2*halves+1))
                # Batch slopes instead of reducing one tiny array per candidate.
                for start in range(0, len(rows), 256):
                    take=slice(start,start+256)
                    x=centres[rows[take],None]-1
                    dx=np.rint(halves[cols[take],None]*y/h).astype(int)
                    left=broad[row+y,x-dx].mean(axis=1)>=.85
                    if left.any() and (broad[row+y,(x+dx)[left]].mean(axis=1)>=.85).any():
                        return True
    return False

@lru_cache(maxsize=16)
def _rim_offsets(radius):
    """For integer centres, translate the circumference unless rounding could tie."""
    theta=np.arange(24)*np.pi/12
    directions=np.array([np.cos(theta),np.sin(theta)])
    points=directions[None,:,:]*np.array([radius-.4,radius+.4,radius*.56,radius*1.6])[:,None,None]
    if np.any(np.abs(np.abs(points-np.rint(points))-.5)<1e-7):
        return None
    return np.rint(points).astype(int)


def _line_rings(plane,xx,yy,radius,cache):
    # Contiguous row of candidate centres. Edge replication is equivalent to
    # clip in rings(). A window is a view; only sampled rows are materialized.
    offsets=_rim_offsets(radius)
    if offsets is None or radius>12:
        return rings(plane,xx,yy,radius)
    if "plane" not in cache:
        cache["plane"]=np.pad(np.ascontiguousarray(plane),20,mode="edge")
    strips=np.lib.stride_tricks.sliding_window_view(cache["plane"],len(xx),axis=1)
    rim1,rim2,core,outer=strips[20+yy[0]+offsets[:,1],20+xx[0]+offsets[:,0]]
    # Original thresholds on exactly 24 samples, with leader_tip disabled.
    return ((np.count_nonzero(rim1|rim2,axis=0)>=21) &
            (np.count_nonzero(core,axis=0)<12) & (np.count_nonzero(outer,axis=0)<14))


def spans(ink,box,axis,*,cache=None):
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
    if cache is None:cache={}
    for (j,a),(_,z) in zip(zip(y[::2],x[::2]),zip(y[1::2],x[1::2])):
        if z-a<max(35,2*digit) or not a<centre<z or t+1<j+top<b-1:continue
        j=int(j+top)
        # Search on the line, allowing subpixel drawing and raster rounding.
        xx=np.arange(max(0,a-1),min(plane.shape[1],z+1))
        yy=np.full_like(xx,j)
        possible=np.zeros_like(xx,dtype=bool)
        for radius in range(max(3,round(.15*digit)),min(12,round(.31*digit))+1):
            possible |= _line_rings(plane,xx,yy,radius,cache)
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
    buffers={}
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
        found=spans(image,rect,0,cache=buffers.setdefault((view,0),{}))
        found+=spans(image,rect,1,cache=buffers.setdefault((view,1),{}))
        if len(found)==1:record.update(found[0])
        info[mid]=record
    return info
