"""Locate labelled interior fittings within registered projection rows."""
from collections import defaultdict
from itertools import pairwise
from .casework_resolution import centre,only
from .wall_zones import inside

def intervals(lines,box):
    # Long strokes and broken outlines are both valid. Sum only the union
    # of horizontal ink, never duplicate strokes or whitespace between dashes.
    left,top,right,bottom=box
    width=right-left
    groups=defaultdict(set)
    for a,t,b,u in lines:
        if not (top<t<bottom and abs(t-u)<.2 and left<=a<b<=right):continue
        groups[t].add((a,b))
    edges=[]
    for y,segments in sorted(groups.items()):
        end=left;covered=0
        for a,b in sorted(segments):
            covered+=max(0,b-max(end,a));end=max(end,b)
        if covered>=.45*width and min(segments)[0]<left+.25*width and end>right-.25*width:
            edges.append(y)
    for y,u in pairwise(edges):
        sides={a for a,t,b,v in lines if left<=a<=right and abs(a-b)<.2
               and y-.25<=t<v<=u+.25 and v-t>.1*(u-y)}
        if sides and min(sides)<left+.2*width and max(sides)>right-.2*width:
            yield (min(sides),y,max(sides),u)

def locate(frame,rows,match,allowed):
    # Assign labels to physical bays, which can span several separate doors.
    # Without a unique pair of boundaries a label can support location only.
    labels={k:b for k,(b,t) in frame['labels'].items() if match(t) and (not allowed or k in allowed)}
    result=[]
    lines=set(frame['lines'])
    for i,row in enumerate(rows):
        zones=defaultdict(list)
        for reg in row['regions']:zones[reg['bay']].append(reg['box'])
        for bay,faces in zones.items():
            box=(min(b[0] for b in faces),row['top'],max(b[2] for b in faces),row['bottom'])
            refs=sorted(k for k,b in labels.items() if inside(box,centre(b)))
            if not refs:continue
            slots=list(intervals(lines,box))
            groups=defaultdict(list)
            for k in refs:
                slot=only(q for q in slots if inside(q,centre(labels[k])))
                groups[slot].append(k)
            found=[dict(box=list(q),refs=tags) for q,tags in groups.items() if q]
            result.append(dict(bay=bay,row=i,refs=refs,positions=sorted(found,key=lambda q:q['box'][1]),
                               unbound=groups.get(None,[])))
    return result

def validate(data,ev):
    from .lab import require
    from .view_registration import fit_axis
    from .general_resolution import has
    plan=data['plan']
    v=data['elevation']
    labels={k:t for k,w,_,t in ev['labels'] if w==v}
    used=set()
    for role,hits in data['interiors'].items():
        for hit in hits:
            require(0<=hit['row']<len(data['rows']),'missing interior row')
            row=data['rows'][hit['row']]
            regions=row['regions']
            left,_,right,_=plan['outline']
            edges=[regions[0]['box'][0]]+[q['box'][2] for q in regions]
            fit=fit_axis([left,*plan['seams'],right],edges,tolerance=.02)
            require(fit is not None,'interior not registered')
            refs=hit['refs']
            require(refs and all(has(role,labels.get(k,'')) for k in refs),'missing interior reference')
            bound=list(hit['unbound'])
            last=row['top']
            for slot in hit['positions']:
                a,t,b,u=slot['box']
                require(last<=t<u<=row['bottom'] and slot['refs'],'overlapping interior positions')
                last=u
                bounds=[fit.project(x) for x in [left,*plan['seams'],right]]
                owner=only(k for k,(l,r) in zip(plan['bays'],pairwise(bounds)) if l-.3<=a<b<=r+.3)
                require(owner==hit['bay'],'interior outside its bay')
                bound.extend(slot['refs'])
            require(sorted(bound)==sorted(refs) and not used.intersection(bound)
                    and len(set(bound))==len(bound),'duplicate interior evidence')
            used.update(bound)
