def area(box):
    x,y,u,v=box
    return max(0,u-x)*max(0,v-y)
def intersection(a,b):
    return [max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]
def clipped(box,frame,rotate):
    ov=intersection(box,frame)
    if area(ov)<.49*area(box) or not area(ov):return None
    l,t,r,b=frame
    x,y,u,v=[round(1000*(z-o)/s) for z,o,s in zip(ov,[l,t]*2,[r-l,b-t]*2)]
    if x>=u or y>=v:return None
    return [1000-v,x,1000-y,u] if rotate else [x,y,u,v]
