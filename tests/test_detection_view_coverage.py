from copy import deepcopy

from agents.detection_shared_sources import KEYS, freeze_zones, refined_zones
from agents.detection_view_coverage import better_coverage, view_coverage


def test_independent_source_regions_inside_one_coarse_view_in_any_orientation():
    regions = [(10, 10, 44, 85), (52, 10, 92, 85), (130, 10, 160, 65)]
    def make(boxes, turn):
        converted = []
        for x, y, r, b in boxes:
            for _ in range(turn):
                x, y, r, b = 200-b, x, 200-y, r
            converted.append(dict(zip(KEYS, (x, y, r, b))))
        return converted

    for turn in range(4):
        def check(rects):
            sources = [dict(page_number=1, candidate_region_id=str(i), basis="mistral_graphic_region", bbox=b)
                       for i, b in enumerate(make(regions, turn))]
            views = [dict(page_number=1, group_id=str(i), bbox=b) for i, b in enumerate(make(rects, turn))]
            return view_coverage(dict(visual_groups=views, classifications=[
                dict(group_id=g["group_id"], evidence_class="object_evidence") for g in views]), sources)[1]
        before = check([(8, 8, 94, 88), regions[2]])
        assert before["combined"] == ["0", "1"]
        assert before["matched"] == ["2"]
        assert better_coverage(before, check(regions))
        assert not better_coverage(before, check(regions[:2]))
        assert not better_coverage(before, before)


def test_physical_extent_and_label_are_independent_and_refs_keep_distinct_runs():
    source = {"S":dict(group_id="s", bbox=dict(zip(KEYS,(100,200,1100,1200))), page_number=3)}
    label = dict(mark="xx", source="S", anchor="v", role="reference", target_basis="label_only",
                 bounds=[], label_bounds=[400,450,500,510], witness="printed callout")
    runs = [dict(label, bounds=b, target_basis="matching_projection", witness="partition agrees with elevation")
            for b in ([30,40,230,270],[650,30,840,190])]
    assert refined_zones([label], runs) == runs
    c = freeze_zones(source,runs,{},{"v":"v"})
    assert len(c["proposals"]) == 2
    for row in c["proposals"]:
        assert row["bbox"] != row["label_bbox"]
        assert row["role"] == "reference"
    spurious = dict(label,bounds=label["label_bounds"],target_basis="outline")
    only = freeze_zones(source,[spurious],{},{"v":"v"})["proposals"][0]
    assert only["target_basis"] == "label_only"
    assert only["bbox"] == only["label_bbox"]
    wrong = deepcopy(spurious)
    wrong["role"] = "depiction"
    assert not freeze_zones(source,[wrong],{},{"v":"v"})["proposals"]


def test_consistent_review_frame_error_requires_two_independent_matches():
    from agents.detection_view_coverage import repair_review_scale
    frames = {3:dict(review_dimensions=dict(width=100,height=100),fusion_dimensions=dict(width=200,height=200))}
    graphics, views = [], []
    for ordinal, values in enumerate(((12,8,25,32),(35,60,65,92))):
        bbox = dict(zip(KEYS,values))
        views.append(dict(group_id=str(ordinal),bbox=bbox,core_bbox=dict(bbox),page_number=3))
        graphics.append(dict(page_number=3,basis="mistral_graphic_region",bbox={k:v*2 for k,v in bbox.items()}))
    payload=dict(visual_groups=views,classifications=[dict(group_id=g["group_id"],evidence_class="object_evidence") for g in views])
    assert not repair_review_scale(deepcopy(payload), graphics[:1], frames)
    assert len(repair_review_scale(payload, graphics, frames)) == 1
    assert [v["bbox"] for v in views] == [r["bbox"] for r in graphics]
    assert not repair_review_scale(payload, graphics, frames)


def test_split_needs_two_independently_observed_children():
    from agents.detection_conflict_resolver import apply_detection_conflict_admissions, build_detection_conflict_targets
    def box(values):
        return dict(zip(KEYS,values))
    whole=box((10,10,150,110))
    payload={"visual_groups":[dict(group_id="parent",page_number=1,bbox=whole)],
             "classifications":[dict(group_id="parent",evidence_class="object_evidence")]}
    sources=[dict(page_number=1,basis="mistral_graphic_region",candidate_region_id=str(n),bbox=box(b))
             for n,b in enumerate(((10,10,60,110),(67,10,150,110)))]
    targets=build_detection_conflict_targets(candidate_regions=sources,**payload)
    assert len(targets)==2
    decisions=[dict(target_id=t["target_id"],disposition="admit_object_evidence",bbox=t["bbox"],core_bbox=t["bbox"],
                    representation_kind="elevation",visual_witness="drawn frame and subdivisions") for t in targets]
    incomplete=decisions[:1]+[dict(target_id=targets[1]["target_id"],disposition="unresolved",visual_witness="unclear")]
    result,_=apply_detection_conflict_admissions(payload=payload,targets=targets,decisions=incomplete)
    assert result==payload
    result,audit=apply_detection_conflict_admissions(payload=payload,targets=targets,decisions=decisions)
    assert len(result["visual_groups"])==2 and all(g["group_id"]!="parent" for g in result["visual_groups"])
    assert [a["replaced_coarse_view"] for a in audit]==["parent","parent"]


def test_orientation_uses_local_word_direction_without_rotating_saved_source():
    from agents.ocr_pair_fusion import project_readings, merge_readings
    from agents.detection_item_review import upright_turn, view_facts
    rows=[dict(text="drawing",confidence=.9,polygon=[(a,60),(a,32),(a+8,32),(a+8,60)]) for a in range(1,35,5)]
    projected=project_readings("google","page",4,rows,(100,100),(100,100))
    history=merge_readings(projected,[])["directions"]
    assert upright_turn(history,4)==3
    bounds=dict(zip(KEYS,(0,0,100,100)))
    facts=[dict(fact_id="a",text="Section of unit",bbox=dict(zip(KEYS,(10,40,20,60))))]
    package=dict(source_facts=facts,bbox=bounds)
    assert view_facts(package,3)["a"]["center_in_view_1000"]==[500,150]
    assert facts[0]["bbox"]["top_left_x"]==10


def test_truncated_resolver_retries_once_with_larger_output_budget(monkeypatch):
    from types import SimpleNamespace
    from agents import anthropic_adapter as adapter
    target=dict(target_id="V75-C001",page_number=1,bbox=dict(zip(KEYS,(1,1,20,20))))
    crop=dict(target_id=target["target_id"],page_number=1,bytes=b"pixels",crop_dimensions=dict(width=20,height=20),
              review_crop_bbox=target["bbox"])
    monkeypatch.setattr(adapter,"build_detection_v75_conflict_resolver_images",lambda **kw:([crop],{1:b"page"},[]))
    monkeypatch.setattr(adapter,"get_anthropic_client",lambda:object())
    monkeypatch.setattr(adapter,"summarize_detection_provider_call",lambda **kw:{})
    monkeypatch.setattr(adapter,"extract_text_from_claude_response",lambda r:r.text)
    requests=[]
    def stream(client,**request):
        requests.append(request["max_tokens"])
        if len(requests)==1:
            return SimpleNamespace(text='{"decisions":[',stop_reason="max_tokens"),{}
        return SimpleNamespace(text='{"decisions":[{"target_id":"V75-C001","disposition":"unresolved","visual_witness":"blur"}]}',
                               stop_reason="end_turn"),{}
    _,audit=adapter.run_detection_v75_conflict_resolver(page_images=[b""],targets=[target],coordinate_frames={},
                                                        model="fixture",stream_message=stream)
    assert requests==[2048,4096]
    assert audit["batches"][0]["retry"]["batches"][0]["stop_reason"]=="end_turn"
