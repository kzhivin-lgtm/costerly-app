"""Independent linear dimensions from upright crops. Pixel endpoints stay in package coordinates."""
from collections import defaultdict
from statistics import median
import numpy as np
from .surface_geometry import intervals,rect
from .casework_resolution import centre

def tick_rows(ink):
    """A thin axis, extension strokes across it and paired diagonal slashes."""
    h,w=ink.shape
    for t,b in intervals(ink.mean(1)>.23):
        if b-t>2 or t<4 or b+4>=h:continue
        y=(t+b)//2
        strip=ink[t:b+1].any(0)
        for lo,hi in intervals(strip):
            if hi-lo<.2*w:continue
            cross=ink[y-3:y+4].sum(0)>=6
            tips=[]
            for l,r in intervals(cross):
                if r-l>2 or r<lo or l>hi or l<4 or r+4>=w:continue
                # A plain grid intersection is not a dimension tick.
                if any(all(any(ink[y+j*side,x+sign*side*2:x+sign*side*2+1].any()
                               for x in range(l-1,r+2) for j in (2,3)) for side in (-1,1))
                       for sign in (-1,1)):
                    tips.append((l+r)/2)
            if len(tips)>1:yield y,tips

def measured_rows(ink,readings):
    """Keep the nearest centred reading only when independent intervals establish scale."""
    boxes={k:(mm,centre(rect(box,ink))) for k,mm,box in readings if mm and mm>0}
    candidates=[]
    for i,arr in enumerate((ink,ink.T)):
        for y,tips in tick_rows(arr):
            for a,b in zip(tips,tips[1:]):
                if b-a<12:continue
                for k,(mm,c) in boxes.items():
                    dx=abs(c[i]-(a+b)/2);dy=abs(c[1-i]-y)
                    if dx>max(5,.065*(b-a)) or dy>max(14,.024*max(ink.shape)):continue
                    candidates.append(((b-a)/mm,dx+dy*.35,k,('xy'[i],y,a,b),mm))
    # Cluster by length ratio. Do not learn the scale from one repeated numeral.
    votes=defaultdict(set)
    for scale,_,_,_,mm in candidates:
        if mm<=0:continue
        for n in range(-1,2):votes[round(np.log(scale)/.026)+n].add(mm)
    if not votes or max(map(len,votes.values()))<3:return []
    best=[s for s,v in votes.items() if len(v)==max(map(len,votes.values()))]
    if max(best)-min(best)>4:return []
    factor=np.exp(median(best)*.026)
    accepted=[];taken=set()
    for scale,cost,k,tag,mm in sorted(candidates,key=lambda x:(x[1],abs(x[0]-factor),x[2])):
        axis,line,a,b=tag
        if tag in taken or k in taken or abs((b-a)-mm*factor)>max(1.3,.032*(b-a)):continue
        taken.update((tag,k))
        accepted.append(dict(axis=axis,line=line,lo=a,hi=b,mm=mm,ref=k))
    return sorted(accepted,key=lambda s:(s['axis'],s['line'],s['lo']))

def chains(rows):
    groups=defaultdict(list)
    for q in rows:
        if q['axis']=='x':groups[q['line']].append(q)
    return [g for g in groups.values() if len(g)>1 and all(a['hi']==b['lo'] for a,b in zip(g,g[1:]))]

def register(plan,front):
    """Align by a shared chain plus the finer partition contained in its footprint."""
    from .view_registration import fit_axis
    def points(g):return [g[0]['lo']]+[s['hi'] for s in g]
    def widths(g):return [s['mm'] for s in g]
    options={}
    for p in chains(plan):
        for f in chains(front):
            if widths(p)!=widths(f) or len(set(widths(p)))<2:continue
            fit=fit_axis(points(p),points(f))
            if not fit:continue
            for fine in chains(plan):
                if len(fine)<=len(p) or sum(widths(fine))!=sum(widths(p)):continue
                if not set(points(p))<=set(points(fine)):continue
                # Require each proposed new break to be drawn in the other view as well.
                edges={x for s in front if s['axis']=='x' for x in (s['lo'],s['hi'])}
                aligned=[min(edges,key=lambda u:abs(u-fit.project(x))) for x in points(fine)]
                # A filler may shift a projected edge. Keep the predicted point,
                # not the nearest door edge, for the zone boundary.
                if max(abs(fit.project(x)-u) for x,u in zip(points(fine),aligned))>max(2,.01*(aligned[-1]-aligned[0])):continue
                if len(set(aligned))!=len(aligned):continue
                options[tuple(aligned)]=(fine,[fit.project(x) for x in points(fine)],[s['ref'] for s in p+f])
    if len(options)==1:return next(iter(options.values()))
