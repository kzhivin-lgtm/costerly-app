"""Bind pinned PDF coordinates to the exact PNG, before starting Front workers."""
from collections import defaultdict
from io import BytesIO
from PIL import Image
import pymupdf
from .. import lab
from ..casework_vectors import closed_rectangles
from ..scope_resolution import drawing_frame
from tools.probe_cb_block_boundaries import ELEVATION_PROJECTIONS


class Crops(dict):
    """Original image mapping with optional, source-verified drawing channels."""
    def __init__(self,images,geometry):
        super().__init__(images)
        self.geometry=geometry


def extract_planes(doc,p,frames):
    # Keep oblique segments separate from closed cells and orthogonal edges. Skip
    # OCR, dimensions and text extraction. Keep all PDF work on this thread.
    result={}
    for v,reg in frames.items():
        info=p['views'][v]
        lab.require(info['page']==reg['page'],'wrong page')
        pg=doc[reg['page']-1]
        clip,rotation=drawing_frame(pg,reg)
        clip=pymupdf.Rect(clip)
        transform=rotation if rotation is not None else pymupdf.Matrix(1,1)
        turn=pymupdf.Matrix(1,1).prerotate(reg['rotate'])
        pix=pg.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5).prerotate(reg['rotate']),clip=clip*~turn)
        lab.require(lab.digest(pix.tobytes('png'))==p['evidence']['images'][v],'crop mismatch')
        quads=set()
        edges=set()
        diagonals=set()
        for path in pg.get_cdrawings():
            items=path.get('items',())
            if not items:
                continue
            if len(items)>1 or items[0][0] in ('re','qu'):
                quads.update(closed_rectangles(items,transform,clip))
            for item in items:
                if item[0]!='l':
                    continue
                (x,y),(r,b)=item[1:3]
                if min(abs(x-r),abs(b-y))>.2:
                    if max(abs(x-r),abs(b-y))>=1.5:
                        a=pymupdf.Point(x,y)*transform
                        c=pymupdf.Point(r,b)*transform
                        if a in clip and c in clip:
                            diagonals.add(tuple(round(z*1.5-o,2) for z,o in
                                zip((*a,*c),(pix.x,pix.y)*2)))
                    continue
                if max(abs(x-r),abs(b-y))<1:
                    continue
                rect=pymupdf.Rect(min(x,r),min(y,b),max(x,r),max(y,b))*transform
                if clip.x0<=rect.x0<=rect.x1<=clip.x1 and clip.y0<=rect.y0<=rect.y1<=clip.y1:
                    edges.add(tuple(round(a,2) for a in rect))
        result[v]=dict(origin=(pix.x,pix.y),quads=sorted(quads),edges=sorted(edges),diagonals=sorted(diagonals))
    return result


def bind(packets,images,paths,*,prepared=None):
    by_document=defaultdict(list)
    for name,p in packets.items():
        by_document[p['source']['document']].append(name)
    for path in dict.fromkeys(paths):
        if not path.is_file():
            continue
        blob=path.read_bytes()
        names=by_document.pop(lab.digest(blob),[])
        if not names:
            continue
        with pymupdf.open(stream=blob,filetype='pdf') as doc:
            for name in names:
                p=packets[name]
                frames={v:row['frame'] for v,row in p['views'].items()
                        if row['projection'] in ELEVATION_PROJECTIONS and row['content']!='Context'
                        and row.get('frame',{}).get('frame')}
                source = (prepared or {}).get(name)
                native = ({v:source[v] for v in frames} if source is not None
                          else extract_planes(doc,p,frames))
                maps={}
                for v,m in native.items():
                    maps[v]=dict(origin=m['origin'],scale=1.5,sha256=p['evidence']['images'][v],
                        document=p['source']['document'],quads=sorted(set(m['quads'])),edges=m['edges'],diagonals=m['diagonals'])
                images[name]=Crops(images[name],maps)
        if not by_document:
            break


def frames(data,images):
    result={}
    if images is None:
        return result
    lab.require(set(images)==set(data['evidence']['images']),'missing or foreign views')
    for v,im in images.items():
        lab.require(lab.digest(im)==data['evidence']['images'][v],'foreign view pixels')
    for v,projection in data['islands'].items():
        if projection not in ELEVATION_PROJECTIONS or data['view_content'][v]=='Context':
            continue
        sha=data['evidence']['images'][v]
        with Image.open(BytesIO(images[v])) as im:
            result[v]=dict(width=im.width,height=im.height)
        native=getattr(images,'geometry',{}).get(v)
        if native:
            lab.require(native['sha256']==sha and native['document']==data['source']['document'],
                        'foreign native drawing')
            result[v].update(origin=list(native['origin']),scale=native['scale'])
    return result


def pixels(frame,box,unit):
    if not frame or not box:
        return
    w,h=frame['width'],frame['height']
    if unit=='page_points' and 'origin' in frame:
        coords=[round(x*frame['scale']-o,3) for x,o in zip(box,frame['origin']*2)]
    elif unit=='relative_1000':
        coords=[round(a*b/1000,3) for a,b in zip(box,[w,h,w,h])]
    elif unit=='package_pixels':
        coords=list(box)
    else:
        return
    a,b,c,d=coords
    if 0<=a<c<=w and 0<=b<d<=h:
        return coords
