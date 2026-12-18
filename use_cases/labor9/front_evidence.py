"""Local measurements in package pixels. No manufacturing or motion inference."""
from itertools import pairwise
import numpy as np
from .surface_geometry import intervals


def tiers(gray, edges, scale, heights, residual):
    """An ordered height chain must fit one uninterrupted line grid."""
    if not heights or min(heights)*scale<8 or min(np.diff(edges))<12:return
    strong=np.ones(len(gray),dtype=bool)
    for x,y in pairwise(edges):
        strong &= (gray[:,round(x)+2:round(y)-1]<145).mean(1)>.96
    runs=intervals(strong)
    lines=[(a+b)/2 for a,b in runs if b-a<=max(2,scale*6)]
    matches=[]
    for i in range(len(lines)-len(heights)):
        cut=lines[i:i+len(heights)+1]
        if all(abs(b-a-mm*scale)<=1.5+.025*mm*scale for (a,b),mm in zip(pairwise(cut),heights)):
            matches.append(cut)
    if len(matches)!=1:return
    cut=matches[0]
    rim=None
    above=[b for a,b in runs if b<cut[0]]
    below=[a for a,b in runs if a>cut[-1]]
    if above and below and residual>0:
        gaps=[cut[0]-above[-1],below[0]-cut[-1]]
        if min(gaps)>2 and abs(sum(gaps)-scale*residual)<=2+.03*scale*residual:
            rim=dict(top_px=gaps[0],bottom_px=gaps[1],scale_px_per_mm=scale)
    return cut,rim


def bounded_stack(gray,left,right,handles):
    """Each handle needs two nearby edges spanning the bay, inside its own pitch."""
    pitch=float(np.median(np.diff(handles)))
    pad=round(.08*(right-left))
    lines=[(a+b)/2 for a,b in intervals((gray[:,left+pad:right-pad]<185).mean(1)>.85)
           if b-a<.14*pitch]
    regions=[]
    for h in handles:
        above=[y for y in lines if .08*pitch<h-y<.9*pitch]
        below=[y for y in lines if .08*pitch<y-h<.9*pitch]
        if not above or not below:return
        a,b=above[-1],below[0]
        if not .75*pitch<=b-a<=1.1*pitch or (regions and regions[-1][-1]>a):return
        regions.append([left,a,right,b])
    return regions


def inset_contents(gray,edges,top,bottom,height_px):
    """Find isolated repeated silhouettes inside an independently sized shelf band."""
    if len(edges)<3 or min(np.diff(edges))<35 or height_px<24:return []
    rows=[(a+b)/2 for a,b in intervals((gray[:,edges[0]:edges[-1]]<205).mean(1)>.85)
          if top<=a and b<=bottom and b-a<.04*height_px]
    pairs=[(a,b) for a,b in pairwise(rows) if abs(b-a-height_px)<.05*height_px]
    if len(pairs)!=1:return []
    t,b=map(round,pairs[0])
    boxes=[]
    for l,r in pairwise(edges):
        # Ignore divider strokes. A cut or attached silhouette is inconclusive.
        x,y=l+round(.07*(r-l)),t+round(.06*(b-t))
        tile=gray[y:b-(y-t),x:r-(x-l)]<205
        dy,dx=np.where(tile)
        if not len(dx):continue
        u,v,w,h=map(int,(dx.min(),dy.min(),dx.max()+1,dy.max()+1))
        if min(u,v,tile.shape[1]-w,tile.shape[0]-h)<.04*min(tile.shape):continue
        if w-u<.35*(r-l) or h-v<.25*height_px or tile[v:h,u:w].mean()<.8:continue
        boxes.append([x+u,y+v,x+w,y+h])
    if len(boxes)<2:return []
    if any(np.ptp([box[i] for box in boxes])>.06*height_px for i in (1,3)):return []
    return boxes


def edge_strips(edges,fields,ticks,labels,scale):
    """Only adjacent outer intervals co-signed by independent dimension chains.
    Text may be offset, so match the chain's repeated width, not individual labels.
    """
    for side,x,sign in [('left',fields[0][0],-1),('right',fields[-1][1],1)]:
        distances=[(p-x)*sign for p in edges if (p-x)*sign>0]
        if not distances:continue
        gap=min(distances)
        if not 2<=gap<.12*min(r-l for l,r,_ in fields):continue
        l,r=sorted([x,x+sign*gap])
        witnesses={}
        for line,points in ticks:
            if not any(abs(a-l)+abs(b-r)<=1.5 for a,b in pairwise(points)):continue
            for k,mm,y,font in labels:
                if abs(mm*scale-gap)<=.65 and 0<line-y<=1.25*font:
                    witnesses.setdefault(mm,{}).setdefault(line,set()).add(k)
        supported={mm:chains for mm,chains in witnesses.items()
                   if len(chains)>=2 and len(set.union(*chains.values()))>=2}
        if len(supported)==1:
            mm,chains=next(iter(supported.items()))
            yield side,l,r,mm,sorted(chains),sorted(set.union(*chains.values()))
