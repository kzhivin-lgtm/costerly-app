"""Compute a working label box in page pixels without changing its source or text."""
from math import ceil, floor, isfinite
from statistics import median

import cv2
import numpy as np


def _clip(box, size, margin=0):
    x, y, u, v = box
    h, w = size
    return max(0, floor(x) - margin), max(0, floor(y) - margin), min(w, ceil(u) + margin), min(h, ceil(v) + margin)


def padded(box, size, height):
    """Round the glyph margin once. Only a physical page edge can limit it."""
    pad = max(1, round(0.10 * height))
    extent = _clip(box, size)
    out = _clip(extent, size, pad)
    actual = tuple(abs(a-b) for a,b in zip(out, extent))
    return dict(box=out, extent=extent, pad=pad, height=height, margin=actual,
                page_limited=any(p < pad for p in actual))


def _axis_for_height(stats, valid):
    # Determine which dimension measures character height, never the reading
    # direction. Do not decide between '60' and '09' here.
    if len(valid) < 2:
        return None
    centers = stats[valid, :2] + stats[valid, 2:4] / 2
    dx, dy = np.ptp(centers, axis=0)
    if dx == dy:
        return None
    return 0 if dx > dy else 90


def measure(gray, box, digits, axis, *, adaptive=True, refine=True, shape_axis=False):
    """A single contour attempt. Failure is a diagnostic, not a working rectangle."""
    x,y,u,v = _clip(box, gray.shape)
    if u <= x or v <= y:
        return dict(uniform=False, reason='no_geometry', pieces=0)
    roi = gray[y:v,x:u]
    mask = (cv2.threshold(roi,0,255,cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
            if adaptive else (roi<224).astype('uint8'))
    n,labels,stats,_ = cv2.connectedComponentsWithStats(mask,connectivity=8)
    valid = [i for i in range(1,n) if stats[i,4]>=3]
    if not valid:
        return dict(uniform=False, reason='no_contour', pieces=0)
    if refine:
        if axis is None and shape_axis and len(valid)==digits:
            axis = _axis_for_height(stats, valid)
        if axis is not None:
            heights=stats[:,2 if axis%180==90 else 3]
            tallest=max(heights[i] for i in valid)
            valid=[i for i in valid if heights[i]>=.5*tallest]
    parts=[(int(l),int(t),int(l+w),int(t+h)) for l,t,w,h,_ in stats[valid]]
    if any(l==0 or t==0 or r>=u-x or b>=v-y for l,t,r,b in parts):
        return dict(uniform=False, reason='edge', pieces=len(parts))
    if len(parts)!=digits or (refine and axis is None):
        return dict(uniform=False, reason='uncertain', pieces=len(parts))
    tight=(min(l for l,_,_,_ in parts),min(t for _,t,_,_ in parts),
           max(r for _,_,r,_ in parts),max(b for _,_,_,b in parts))
    vertical=axis%180==90 if refine else tight[2]-tight[0]<tight[3]-tight[1]
    height=median((r-l) if vertical else (b-t) for l,t,r,b in parts)
    if refine:
        fringe=cv2.dilate(np.isin(labels,valid).astype('uint8'),np.ones((3,3),np.uint8))
        yy,xx=np.where((fringe>0) & (roi<224))
        if not len(xx):
            return dict(uniform=False, reason='uncertain', pieces=len(parts))
        tight=(int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1))
    l,t,r,b=tight
    return dict(uniform=True, pieces=len(parts), **padded((x+l,y+t,x+r,y+b),gray.shape,height))


def working_box(gray, box, digits, axis=None):
    """One bounded retry when touching. All located results receive a margin."""
    if box is None or len(box)!=4 or not all(isfinite(v) for v in box):
        return dict(box=None,pad=None,uniform=False,reason='unlocated')
    x,y,u,v=_clip(box,gray.shape)
    if u<=x or v<=y:
        return dict(box=None,pad=None,uniform=False,reason='unlocated')
    start=(x,y,u,v)
    short=min(u-x,v-y)
    search=None
    result=(measure(gray,start,digits,axis,shape_axis=True) if digits
            else dict(uniform=False,reason='not_plain_digits'))
    if result.get('reason')=='edge':
        extra=max(2,ceil(.10*short))
        candidate=_clip(start,gray.shape,extra)
        if candidate!=start:
            search=candidate
            result=measure(gray,search,digits,axis,shape_axis=True)
            if result['uniform']:
                # Never turn a neighboring component into the selected mark.
                l,t,r,b=result['extent']
                if r<=x or l>=u or t>=v or b<=y:
                    result=dict(uniform=False,reason='unrelated')
    if not result['uniform']:
        # Preserve the whole original extent. A guessed margin is flagged,
        # never reported as an independently verified contour.
        result.update(padded(start,gray.shape,short))
    result.update(source_box=tuple(box),search=search,
                  method=('retry' if search else 'contour') if result['uniform'] else 'fallback')
    return result
