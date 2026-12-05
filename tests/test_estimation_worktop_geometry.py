import pytest

from tools.estimation_worktop_geometry import (bind_worktop_cutouts, worktop_geometry,
    bind_source_contour, dimensioned_source_outline, MAX_SOURCE_CONTOURS, MAX_SOURCE_POLYGON_POINTS)


def correspondence_case():
    def face(ident,box):
        l,t,r,b=box
        return {'id':ident,'bbox':box,'polygon':[(l,t),(r,t),(r,b),(l,b)]}
    side={'view_id':'side','object_id':'one','projection':'Side view','width':1000,'height':1000,
          'candidates':[face('edge',[100,400,900,420])]}
    top={'view_id':'plan','object_id':'one','projection':'Top view','width':1000,'height':1000,
         'candidates':[face('wrong',[100,100,500,300]),face('return',[600,100,800,900])]}
    def anchor(ident,vid,axis,ends,value):
        return {'source_id':ident,'view_id':vid,'object_id':'one','axis':axis,'bounds':ends,
                'value_mm':value,'label':str(value),'unit_basis':'mm'}
    anchors={a['source_id']:a for a in [anchor('side-span','side','x',[100,900],800),
        anchor('plan-span','plan','y',[100,900],800),anchor('plan-depth','plan','x',[600,800],200)]}
    views={'side':side,'plan':top}
    edge=bind_source_contour({'view_id':'side','candidate_ids':['edge']},views,'one')
    wrong=bind_source_contour({'view_id':'plan','candidate_ids':['wrong']},views,'one',plan=True)
    return views,anchors,edge,wrong


def test_cross_view_match_rotates_axes_and_rejects_neighbouring_bay():
    from tools.estimation_worktop_geometry import corresponding_plan_contour,source_contour_dimensions
    views,anchors,edge,wrong=correspondence_case()
    top,proof=corresponding_plan_contour(edge,views,anchors,'one',wrong)
    assert top['candidate_ids']==['return']
    assert proof['rejected_plan_source']['candidate_ids']==['wrong']
    assert {k:v['mm'] for k,v in source_contour_dimensions(top,views,anchors).items()}=={'length':800,'width':200}


def test_ambiguous_matching_plan_stays_unknown_until_depth_disambiguates():
    from tools.estimation_worktop_geometry import corresponding_plan_contour
    views,anchors,edge,wrong=correspondence_case()
    views['plan']['candidates'].append({'id':'another','bbox':[100,100,500,900],
        'polygon':[(100,100),(500,100),(500,900),(100,900)]})
    assert corresponding_plan_contour(edge,views,anchors,'one',wrong)==(None,None)
    top,proof=corresponding_plan_contour(edge,views,anchors,'one',wrong,{'width':{'mm':200}})
    assert top['candidate_ids']==['return']


def test_top_printed_dimensions_need_both_footprint_endpoints():
    from tools.estimation_worktop_geometry import source_contour_dimensions
    views,anchors,edge,wrong=correspondence_case()
    assert source_contour_dimensions(wrong,views,anchors)=={}


def test_cross_view_correction_reaches_parts_without_borrowing_another_bays_number():
    from tools.estimation_document_components import bind,compile_components
    views,anchors,edge,wrong=correspondence_case()
    views['source']={'view_id':'source','object_id':'one','projection':'Axonometric view',
        'width':1000,'height':1000,'page':1,'bbox_normalized':[0,0,1,1],
        'candidates':[{'id':'carrier','bbox':[100,400,900,420],
            'polygon':[(100,400),(900,400),(900,420),(100,420)]}]}
    for view in views.values():view.update(page=1,bbox_normalized=[0,0,1,1])
    anchors['other-bay']={'source_id':'other-bay','object_id':'one','view_id':'source','axis':'x',
        'bounds':[100,500],'label':'400','value_mm':400,'unit_basis':'mm'}
    observations={vid:{'id':vid,'object_id':'one','role':'fixed_open_shelf' if vid=='source' else 'linked_view_context',
        'source':{'view_id':vid,'page':1,'bbox_normalized':[0,0,1,1]}} for vid in views}
    notes=[{'axis':axis,'source_ref':'dimension:'+ident,'quote':anchors[ident]['label'],
        'number':anchors[ident]['value_mm'],'unit':'mm','bbox_crop_1000':None}
        for axis,ident in [('length','other-bay'),('width','plan-depth')]]
    response={'components':[{'object_id':'one','role':'fixed_open_shelf','surfaces':[{
        'observation_ids':list(observations),'physical_source':{'view_id':'source','candidate_ids':['carrier']},
        'elevation_source':{'source_placement':'The return shelf over the drawer bank.',
            'view_id':'side','candidate_ids':['edge']},
        'plan_source':{'view_id':'plan','candidate_ids':['wrong']},'dimension_notes':notes}]}]}
    binding=bind(response,observations,{'one':{}},anchors,views)
    surface=binding['components'][0]['surfaces'][0]
    assert surface['plan_source']['candidate_ids']==['return']
    assert surface['unbound_dimension_readings']['length']['mm']==400
    parts={'objects':{'one':{'blocks':[],'shared_parts':[]}}}
    inventory={'objects':{'one':{'items':[],'source_review_findings':[]}}}
    printed={vid:[a for a in anchors.values() if a['view_id']==vid] for vid in views}
    compile_components(parts,inventory,{'islands':{vid:v['projection'] for vid,v in views.items()}},views,
        {'objects':{'one':{'printed_dimensions':printed}}},binding)
    shelf=parts['objects']['one']['shared_parts'][0]['parts'][0]
    assert shelf['dimensions']['length']['mm']==800 and shelf['dimensions']['width']['mm']==200
    assert shelf['quantity']==1


def source_plan():
    ring = [(100,100),(900,100),(900,300),(300,300),(300,900),(100,900)]
    return {'view_id':'plan','object_id':'one','projection':'Top view','width':1000,'height':1000,
            'candidates':[{'id':'L','polygon':ring,'bbox':[100,100,900,900]}]}


def test_source_contour_preserves_concavity_and_calculates_its_area_not_its_envelope():
    view=source_plan()
    bound=bind_source_contour({'view_id':'plan','candidate_ids':['L'],'polygon_crop_1000':[]}, {'plan':view}, 'one', plan=True)
    dims={'length':{'mm':800},'width':{'mm':800}}
    outline=dimensioned_source_outline(bound,dims)
    assert outline['polygon_px']==view['candidates'][0]['polygon']
    assert outline['area_m2']==pytest.approx(.28)
    assert outline['area_m2'] < .8*.8
    assert outline['geometry_basis']=='native_source_contour'
    assert bound['candidate_ids']==['L']


@pytest.mark.parametrize('n',[MAX_SOURCE_CONTOURS-1,MAX_SOURCE_CONTOURS,MAX_SOURCE_CONTOURS+1])
def test_native_contour_bound_is_shared_and_never_truncates(n):
    view=source_plan()
    view['candidates']=[{'id':str(i),'polygon':[(i*10,0),((i+1)*10,0),((i+1)*10,20),(i*10,20)],
                         'bbox':[i*10,0,(i+1)*10,20]} for i in range(n)]
    source={'view_id':'plan','candidate_ids':[str(i) for i in range(n)],'polygon_crop_1000':[]}
    if n>MAX_SOURCE_CONTOURS:
        with pytest.raises(ValueError,match='limit'):bind_source_contour(source,{'plan':view},'one',plan=True)
    else:
        bound=bind_source_contour(source,{'plan':view},'one',plan=True)
        assert len(bound['candidate_ids'])==n and bound['bbox_px']==[0,0,n*10,20]


@pytest.mark.parametrize('n',[MAX_SOURCE_POLYGON_POINTS-1,MAX_SOURCE_POLYGON_POINTS,MAX_SOURCE_POLYGON_POINTS+1])
def test_image_outline_bound_below_exact_and_over(n):
    from math import cos,sin,pi
    source={'view_id':'plan','candidate_ids':[],
            'polygon_crop_1000':[[500+400*cos(i*2*pi/n),500+400*sin(i*2*pi/n)] for i in range(n)]}
    if n>MAX_SOURCE_POLYGON_POINTS:
        with pytest.raises(ValueError,match='bounds'):bind_source_contour(source,{'plan':source_plan()},'one',plan=True)
    else:
        bound=bind_source_contour(source,{'plan':source_plan()},'one',plan=True)
        assert len(bound['polygons_px'][0])==n and bound['geometry_basis']=='model_traced_source_contour'


@pytest.mark.parametrize('change',[{'view_id':'foreign'}, {'candidate_ids':['missing']},
                                 {'candidate_ids':['L','L']},
                                 {'candidate_ids':[],'polygon_crop_1000':[[0,0],[900,900],[0,900],[900,0]]}])
def test_source_contour_rejects_foreign_unknown_duplicate_or_crossed_geometry(change):
    source={'view_id':'plan','candidate_ids':['L'],'polygon_crop_1000':[],**change}
    with pytest.raises(ValueError):bind_source_contour(source,{'plan':source_plan()},'one',plan=True)


def test_elevation_cannot_provide_the_plan_even_when_it_has_a_valid_native_contour():
    view={**source_plan(),'projection':'Front elevation'}
    with pytest.raises(ValueError,match='projection'):
        bind_source_contour({'view_id':'plan','candidate_ids':['L'],'polygon_crop_1000':[]},{'plan':view},'one',plan=True)
    with pytest.raises(ValueError,match='foreign'):
        bind_source_contour({'view_id':'plan','candidate_ids':['L'],'polygon_crop_1000':[]},{'plan':source_plan()},'another',plan=True)


@pytest.mark.parametrize('pen_weight',[0,.36])
def test_periodic_hidden_source_boundary_closes_gaps_without_replacing_it_with_a_bbox(pen_weight):
    from tools.estimation_hidden_contours import hidden_contours
    lines=[]
    ring=[(0,0),(100,0),(100,40),(0,40),(0,0)]
    for a,b in zip(ring,ring[1:]):
        size=abs(b[0]-a[0])+abs(b[1]-a[1])
        for start in range(0,size,15):
            point=lambda t:(a[0]+(b[0]-a[0])*t/size,a[1]+(b[1]-a[1])*t/size)
            lines.append((point(start),point(min(start+10,size)),pen_weight,(0.,0.,0.),len(lines)))
    before=list(lines)
    candidates=hidden_contours(lines)
    assert lines==before
    assert len(candidates)==1 and candidates[0]['bbox']==[0,0,100,40]
    assert candidates[0]['bridge_count']>=3 and candidates[0]['geometry_basis']=='native_periodic_hidden_boundary'
    assert candidates[0]['area']==pytest.approx(4000)


def test_solid_or_irregularly_gapped_geometry_does_not_become_a_hidden_plane():
    from tools.estimation_hidden_contours import hidden_contours
    solid=[((0,0),(100,0),0,(0.,0.,0.),0),((100,0),(100,40),0,(0.,0.,0.),1),
           ((100,40),(0,40),0,(0.,0.,0.),2),((0,40),(0,0),0,(0.,0.,0.),3)]
    assert hidden_contours(solid)==[]
    x=0;irregular=[]
    for i,gap in enumerate((2,3,4,9,15)):
        irregular.append(((x,0),(x+10,0),.36,(0.,0.,0.),i));x+=10+gap
    assert hidden_contours(irregular)==[]


def test_edge_repair_options_select_one_coplanar_band_inside_the_original_owner():
    from tools.estimation_worktop_geometry import source_edge_choices
    boxes={'left':[100,400,500,420],'right':[500,400,900,420],
           'lower':[100,420,900,440],'shelf':[100,200,900,220]}
    view={'view_id':'front','object_id':'one','projection':'Front elevation','width':1000,'height':1000,
          'candidates':[{'id':i,'bbox':b,'polygon':[(b[0],b[1]),(b[2],b[1]),(b[2],b[3]),(b[0],b[3])]} for i,b in boxes.items()]}
    anchors={'a':{'view_id':'front','axis':'x','bounds':[100,900],'value_mm':800,'source_id':'a'}}
    choices=source_edge_choices({'view_id':'front','candidate_ids':['left','right','lower']},
        {'front':view},{'length':{'mm':800}},anchors)
    assert {tuple(c['candidate_ids']) for c in choices}=={('left','right'),('lower',)}
    assert all(c['bbox_span_mm']==[800,20] for c in choices)


def test_source_outside_ring_removes_retraced_leader_without_smoothing_true_shape():
    from tools.estimation_worktop_geometry import source_outside_ring
    polygon=[(0,0),(100,0),(100,20),(60,20),(70,30),(60,20),(100,20),(100,40),(0,40)]
    clean=source_outside_ring(polygon)
    assert all(x in (0,100) for x,y in clean)
    ring=source_plan()['candidates'][0]['polygon']
    assert source_outside_ring(ring)==ring


def test_dimension_rectangle_needs_four_source_edges_and_cannot_cover_an_l_shaped_void():
    from tools.estimation_worktop_geometry import dimension_rectangles
    view={'view_id':'plan','projection':'Top view','width':1000,'height':1000,'candidates':[
        {'id':'left','bbox':[100,100,500,300],'polygon':[(100,100),(500,100),(500,300),(100,300)]},
        {'id':'right','bbox':[500,100,900,300],'polygon':[(500,100),(900,100),(900,300),(500,300)]}]}
    anchors=[{'axis':'x','bounds':[100,900],'value_mm':800,'source_id':'x'},
             {'axis':'y','bounds':[100,300],'value_mm':200,'source_id':'y'}]
    candidate,=dimension_rectangles(view,anchors)
    assert candidate['bbox']==[100,100,900,300] and candidate['source_refs']==['x','y']
    view['candidates'][1]={'id':'vertical','bbox':[100,300,300,900],
                         'polygon':[(100,300),(300,300),(300,900),(100,900)]}
    anchors[1].update(bounds=[100,900],value_mm=800)
    assert dimension_rectangles(view,anchors)==[]


def test_worktop_joins_linked_plan_faces_and_requires_finish_evidence_to_split():
    main = [(0, 0), (500, 0), (500, 100), (100, 100), (100, 500), (0, 500)]
    end = [(0, 500), (100, 500), (100, 510), (30, 600), (0, 600)]
    plan = {"view_id": "plan", "width": 600, "height": 700, "candidates": [
        {"id": "main", "polygon": main, "bbox": [0, 0, 500, 500]},
        {"id": "end", "polygon": end, "bbox": [0, 500, 100, 600]},
    ]}
    views = {"plan": plan, "render": {"view_id": "render"}}
    projections = {"plan": "Top view", "render": "Render"}
    proxies = [
        {"view_id": "plan", "axis": axis, "value_mm": 400, "contour_ids": ids,
         "bounds_1000": [0, 100 * 1000 / size],
         "projection_binding": {"plan_frontage_axis": frontage, "mapped_frontage_px": [100, extent]}}
        for axis, size, frontage, extent, ids in [
            ("x", 600, "y", 600, ["main", "end"]),
            ("y", 700, "x", 500, ["main"]),
        ]
    ]
    blocks = [{"measurements": {"depth_proxy": proxy}} for proxy in proxies]
    printed = {"plan": [
        {"axis": axis, "bounds": [0, 1000], "value_mm": size * 4, "source_id": axis + "-scale"}
        for axis, size in [("x", 600), ("y", 700)]
    ]}
    outline = worktop_geometry(blocks, views, printed, {}, projections)
    assert outline["outer"]["area_m2"] == pytest.approx(1.5496)
    assert [surface["area_m2"] for surface in outline["surfaces"]] == pytest.approx([1.5496])

    reading = {"name": "Fitted kitchen", "characteristics": ["Beveled worktop end has a contrasting finish."]}
    split = worktop_geometry(blocks, views, printed, reading, projections)
    assert [surface["area_m2"] for surface in split["surfaces"]] == pytest.approx([1.44, .1096])
    assert split["seam_source_refs"] == ["plan:end", "plan:main"]
    assert split["finish_evidence"]["view_id"] == "render"
    ambiguous = worktop_geometry(blocks, {"plan": plan}, printed, reading, projections)
    assert ambiguous["outer"]["area_m2"] == split["outer"]["area_m2"]
    assert ambiguous["surfaces"] == []


def test_cutouts_require_one_owned_crop_and_do_not_double_count_overlapping_boxes():
    views = {vid: {"width": 100, "height": 100} for vid in ("plan", "render")}
    projections = {"plan": "Top view", "render": "Render"}
    cutout = {"view_id": "render", "bbox_px": [10, 20, 30, 40], "fixture": "unknown"}
    duplicate = {**cutout, "bbox_px": [11, 21, 31, 41]}
    second = {**cutout, "bbox_px": [40, 20, 60, 40]}
    outside = {**cutout, "bbox_px": [0, 0, 200, 100]}
    foreign = {**cutout, "view_id": "unowned"}
    result = bind_worktop_cutouts([cutout, duplicate, second, outside, foreign], views, projections)
    assert [row["bbox_px"] for row in result] == [cutout["bbox_px"], second["bbox_px"]]
    assert bind_worktop_cutouts([cutout, {**cutout, "view_id": "plan"}], views, projections) == []
