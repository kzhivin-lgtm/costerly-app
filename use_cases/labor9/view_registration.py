"""Local coordinates for a pair of projections. Require an internal witness."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Axis:
    scale:float
    offset:float
    error:float
    landmarks:tuple=()
    def project(self,x):
        return x*self.scale+self.offset

def fit_axis(source,target,*,flip=False,tolerance=.015):
    # Caller provides the two outlines and source partitions. Extra boundaries
    # are permitted on the target (e.g. two door leaves on a single bay).
    a,b=sorted(set(source)),sorted(set(target))
    if len(a)<3 or len(b)<len(a):return
    if flip:b.reverse()
    scale=(b[-1]-b[0])/(a[-1]-a[0])
    offset=b[0]-a[0]*scale
    hits=[]
    for x in a:
        predicted=x*scale+offset
        err,y=min((abs(predicted-y),y) for y in b)
        hits.append((err,y))
    error=max(h[0] for h in hits)/abs(b[-1]-b[0])
    if error>tolerance or len({y for _,y in hits})!=len(a):return
    return Axis(scale,offset,error)

def match_chain(intervals,quads):
    """Use a whole measured chain and an independently drawn rectangle.
    Two outer points alone can fit any unrelated facade."""
    from collections import Counter
    src=sorted({x for s in intervals for x in (s['lo'],s['hi'])})
    if len(src)<4:return
    counts=Counter(x for q in quads for x in q[::2])
    strong=sorted(x for x,n in counts.items() if n>=2)
    # Generate candidates from the widest interval, verify all other landmarks.
    wide=max(intervals,key=lambda s:s['hi']-s['lo'])
    width=wide['hi']-wide['lo']
    found={}
    for a,b in {(q[0],q[2]) for q in quads if q[2]>q[0]}:
        factor=(b-a)/width
        if a not in strong or b not in strong:continue
        points=[min(strong,key=lambda y:abs(y-a-(x-wide['lo'])*factor)) for x in src]
        if len(set(points))!=len(src):continue
        fit=fit_axis(src,points,tolerance=.002)
        if not fit:continue
        if any(abs((v-u)/fit.scale/(r-l)-1)>.1 for l,r,u,v in zip(src,src[1:],points,points[1:])):continue
        found[tuple(points)]=fit
    if len(found)!=1:return
    fit=next(iter(found.values()))
    if all(abs(fit.project(x)-x)<1 for x in src):return Axis(1,0,fit.error)
    # Preserve confirmed local edges when small drafting errors at the ends
    # would otherwise push a short interval across its neighbour.
    return Axis(fit.scale,fit.offset,fit.error,tuple(zip(src,next(iter(found)))))

def projected(span,transform):
    if not transform:return span
    points=dict(transform.get('landmarks',()))
    def coord(x):return points.get(x,x*transform['scale']+transform['offset'])
    return dict(span,lo=coord(span['lo']),hi=coord(span['hi']))
