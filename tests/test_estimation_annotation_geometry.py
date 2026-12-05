"""Contract checks for annotation/physical separation, without document-name rules."""
import json
from math import hypot

import pymupdf
import pytest

from tools.estimation_native_islands import extract_islands
from tools.estimation_annotation_geometry import annotation_geometry


def _run(tmp_path, *, panel_width, annotation_width, ending='arrow', folded=False):
    source = tmp_path / 'source.pdf'
    with pymupdf.open() as doc:
        page = doc.new_page(width=400, height=400)
        for box in [(40, 80, 160, 200), (220, 80, 340, 200)]:
            page.draw_rect(pymupdf.Rect(box), color=(0, 0, 0), width=panel_width)
        root, tip = (20, 250), (300, 110)
        points = [root, (180, 250), tip] if folded else [root, tip]
        for a,b in zip(points, points[1:]):
            page.draw_line(a,b,color=(0,0,0),width=annotation_width)
        if ending=='arrow':
            a=points[-2];v=(a[0]-tip[0],a[1]-tip[1]);length=hypot(*v);u=(v[0]/length,v[1]/length)
            for sign in (-1,1):
                end=(tip[0]+5*u[0]-sign*2*u[1],tip[1]+5*u[1]+sign*2*u[0])
                page.draw_line(tip,end,color=(0,0,0),width=annotation_width)
        else:
            page.insert_text((20,245),'Material note',fontsize=9)
            if ending in {'circle','dot'}:
                page.draw_circle(tip,2,color=(0,0,0),fill=(0,0,0) if ending=='dot' else None,width=annotation_width)
        doc.save(source)
    island={'island_id':'v','page_number':1,'coordinate_frame_pixels':[400,400],
            'bbox':dict(top_left_x=0,top_left_y=0,bottom_right_x=400,bottom_right_y=400)}
    extract_islands(source,{'objects':[{'object_id':'o','islands':[island]}]},tmp_path/'geometry','source')
    return json.loads((tmp_path/'geometry/estimation-offline-all-islands-evidence.json').read_text())['documents']['source'][0]


@pytest.mark.parametrize('panel_width,annotation_width',[(.01,.24),(.24,.24),(.84,.24),(.24,.84),(1.68,1.68)])
def test_annotation_crossing_does_not_partition_thin_or_thick_panels(tmp_path,panel_width,annotation_width):
    view=_run(tmp_path,panel_width=panel_width,annotation_width=annotation_width)
    assert sorted(c['bbox'] for c in view['candidates']) == [[110.,220.,440.,550.],[605.,220.,935.,550.]]
    assert len(view['annotation_geometry'])==1
    assert view['annotation_geometry'][0]['terminal_type']=='arrow'
    assert view['annotation_geometry'][0]['stroke_widths']==pytest.approx([annotation_width])
    assert view['annotation_audit']['width_is_admission_filter'] is False


@pytest.mark.parametrize('ending',['plain','dot','circle'])
def test_non_arrow_terminal_requires_owned_text_and_keeps_both_panels(tmp_path,ending):
    view=_run(tmp_path,panel_width=.24,annotation_width=.24,ending=ending)
    assert len(view['candidates'])==2
    annotation=view['annotation_geometry'][0]
    assert annotation['terminal_type']==ending
    assert annotation['caption']['text'].strip()=='Material note'
    assert len(view['arrows'][0]['tips'][0]['hits'])==1


def test_folded_leader_is_one_annotation_with_local_terminal_direction(tmp_path):
    view=_run(tmp_path,panel_width=.24,annotation_width=.84,folded=True)
    assert len(view['candidates'])==2
    annotation=view['annotation_geometry'][0]
    assert len(annotation['polyline'])==3
    assert len(annotation['indices'])==4  # two shaft segments and two arms


def test_closed_native_geometry_and_unanchored_plain_lines_are_never_erased():
    def line(a,b,i):return (a,b,.24,(0.,0.,0.),i)
    lines=[line((0,0),(10,5),0),line((10,5),(0,10),1),line((0,10),(0,0),2),
           line((0,0),(-100,-50),3),line((100,100),(200,200),4)]
    annotations,excluded=annotation_geometry(lines)
    assert annotations==[] and excluded==set()


def test_external_mirror_callout_is_kept_without_an_interior_label_and_is_not_double_counted():
    from tools.probe_estimation_v7_4_front_evidence import bind_front_roles
    leaders={"A01":{"tips":[{"xy_px":[5,5],"contours":["C01"]}]}}
    readings={"leader_readings":[{"id":"A01","role":"mirror","source_text":"Mirror"}],
              "stroke_readings":[],"direct_labels":[]}
    result=bind_front_roles(readings,leaders=leaders,contours={"C01":[0,0,10,10]},stroke_ids={})
    assert result["counts"]=={"mirror":1}
    assert result["items"][0]["source_ids"]==["A01"]
    readings["direct_labels"]=[{"id":"C01","role":"mirror","source_text":"Mirror"}]
    result=bind_front_roles(readings,leaders=leaders,contours={"C01":[0,0,10,10]},stroke_ids={})
    assert result["counts"]=={"mirror":1}
    readings["leader_readings"][0]["source_text"]=None
    readings["direct_labels"]=[]
    assert bind_front_roles(readings,leaders=leaders,contours={"C01":[0,0,10,10]},stroke_ids={})["items"]==[]
