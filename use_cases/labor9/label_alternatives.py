"""Resolve competing transcriptions of one printed line, without reading new text.
Keep ambiguous readings, distinct nearby notes and original source IDs intact.
"""
from collections import defaultdict
from statistics import median
from itertools import pairwise
import re

def words(text):
    return re.findall(r'[^\W_]+',text.casefold())

def pairs(labels):
    # Sweep on the first coordinate. Require reciprocal, unique overlap.
    matches=defaultdict(list)
    active=[]
    for k in sorted(labels,key=lambda x:(labels[x][0][0],x)):
        b,t=labels[k]
        if len(words(t))<2:continue
        active=[a for a in active if labels[a][0][2]>b[0]]
        for a in active:
            q,u=labels[a]
            if words(u)==words(t):continue
            axis=int(b[3]-b[1]>b[2]-b[0])
            if int(q[3]-q[1]>q[2]-q[0])!=axis:continue
            def shared(i):
                length=max(q[i+2]-q[i],b[i+2]-b[i])
                return (min(q[i+2],b[i+2])-max(q[i],b[i]))/length if length>0 else 0
            if shared(axis)>=.68 and shared(1-axis)>=.52:
                matches[k].append(a);matches[a].append(k)
        active.append(k)
    return [(k,v[0]) for k,v in sorted(matches.items()) if len(v)==1 and k<v[0] and len(matches[v[0]])==1]

def signature(paths,axis):
    """Separated printed glyphs only. Reject joined letters or extra lines
    when gaps, heights or baseline do not give a unique word partition."""
    i=axis;j=1-i
    groups=[]
    for b in sorted(paths,key=lambda q:q[i]):
        l,r,x,y=b[i],b[i+2],b[j],b[j+2]
        if groups and l<=groups[-1][1]+.25:
            prev=groups[-1]
            prev[1:]=[max(prev[1],r),min(prev[2],x),max(prev[3],y)]
        else:groups.append([l,r,x,y])
    if len(groups)<5:return
    h=median(y-x for l,r,x,y in groups)
    if h<=0 or any(not .3*h<=y-x<=1.3*h or not .09*h<=r-l<=1.4*h for l,r,x,y in groups):return
    if min(max(g[k] for g in groups)-min(g[k] for g in groups) for k in (2,3))>.25*h:return
    sizes=[1]
    for left,right in pairwise(groups):
        gap=(right[0]-left[1])/h
        if .06<=gap<=.47:sizes[-1]+=1
        elif .65<=gap<=1.9:sizes.append(1)
        else:return
    if len(sizes)>1:return tuple(sizes)

def resolve(frame,trigger):
    labels=frame['labels'];selected=dict(labels);decisions=[]
    for a,b in pairs(labels):
        ids=(a,b)
        if not any(trigger(labels[k][1]) for k in ids):continue
        boxes=[labels[k][0] for k in ids]
        lo=[min(q[i] for q in boxes) for i in (0,1)]
        hi=[max(q[i+2] for q in boxes) for i in (0,1)]
        axis=int(hi[1]-lo[1]>hi[0]-lo[0])
        def local(q):return all(lo[i]<=(q[i]+q[i+2])/2<=hi[i] for i in (0,1))
        native=[(q,t) for q,t in frame.get('text_boxes',[]) if local(q)]
        candidates={k:words(labels[k][1]) for k in ids}
        proof={}
        if native:
            printed=[s for q,t in sorted(native,key=lambda row:row[0][axis]) for s in words(t)]
            hits=[k for k,v in candidates.items() if v in (printed,printed[::-1])]
            proof=dict(method='pdf_words',tokens=printed)
        else:
            pens=defaultdict(list)
            for w,q in frame.get('label_ink',()):
                if local(q):pens[w].append(q)
            signs={sig for paths in pens.values() if (sig:=signature(paths,axis))}
            if len(signs)!=1:continue
            sig=signs.pop()
            hits=[k for k,v in candidates.items() if tuple(map(len,v)) in (sig,sig[::-1])]
            proof=dict(method='vector_word_lengths',lengths=list(sig))
        if len(hits)!=1:continue
        winner=hits[0];loser=b if winner==a else a
        del selected[loser]
        decisions.append(dict(preferred=winner,alternate=loser,axis=axis,**proof))
    return (dict(frame,labels=selected) if decisions else frame),decisions
