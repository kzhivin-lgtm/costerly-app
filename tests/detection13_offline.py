"""Offline controls. Invoked explicitly in an isolated Detection 13 process."""
from io import BytesIO
from types import SimpleNamespace
from collections import Counter
import json
import time

import httpx
import numpy as np
from PIL import Image
import pymupdf
import pytest

from agents import detection_version as ver, ocr_contract as contract, ocr_adapter as adapter
from agents import google_vision_ocr as google, detection_coordinate_ocr as rapid
from agents import detection_page_fusion as fusion, mistral_ocr_delivery as delivery
from agents import detection_coverage as coverage, detection_tables, pdf_page_inspection as pdf
from agents.detection_working_box import working_box
from agents.detection_vectors import group_count
from agents import document_identity as identity

assert ver.DETECTION_13 and ver.DETECTION_1121 and ver.DETECTION_1120 and ver.DETECTION_1117


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    import socket

    def denied(*args,**kwargs):
        raise AssertionError("offline test attempted network access")
    monkeypatch.setattr(socket.socket,"connect",denied)


def png(size=(200,120)):
    buf = BytesIO()
    Image.new("RGB",size,"white").save(buf,'PNG')
    return buf.getvalue()


def test_mistral_pixel_contract_and_prior_units():
    payload = contract.build_mistral_ocr_request(model=adapter.DEFAULT_MISTRAL_OCR_MODEL,
        document_url='data:image/png;base64,AAAA',profile=contract.OCR_PROFILE_ANNOTATED_PAGE)
    spec = payload['bbox_annotation_format']['json_schema']['schema']
    assert spec['properties']['literal_items']['items']['required']==['a','c']
    assert 'maximum' not in json.dumps(spec) and 'dimension"' not in json.dumps(spec)
    raw = {'literal_items':[{'a':'2 800','c':{'a':1050,'b':20,'c':1120,'d':42}}]}
    image = dict(fusion.rectangle((150,80,1450,620)),image_annotation=raw)
    page = dict(page_number=1, images=[image])
    contract.expand_image_annotations(page)
    assert coverage.annotation_state(image)=='populated'
    item = adapter.build_ocr_evidence([page])['literal_items'][0]
    assert 'category' not in item
    assert fusion.valid(item['bbox'])==(1200,100,1270,122)
    assert adapter._annotation_bbox_to_page_bbox(dict(x1=100,y1=100,x2=200,y2=200),
        source_image_bbox=image)==fusion.rectangle((280,134,410,188))
    assert coverage.annotation_state({})=='missing'
    assert coverage.annotation_state({'image_annotation':{'literal_items':[]}})=='empty'
    assert coverage.annotation_state({'image_annotation':'no JSON'})=='malformed'


def test_identical_retry_and_successful_neighbor(monkeypatch):
    sent = []
    client = httpx.AsyncClient
    def response(req):
        sent.append(req.content)
        if len(sent)==1:
            raise httpx.ReadTimeout("test",request=req)
        return httpx.Response(200,json={'model':adapter.DEFAULT_MISTRAL_OCR_MODEL,
            'pages':[dict(index=0,images=[])],'usage_info':{'pages_processed':1}})
    monkeypatch.setattr(delivery,'get_secret',lambda k,d=None:'local' if k=='MISTRAL_API_KEY' else d)
    monkeypatch.setattr(delivery.httpx,'AsyncClient',
                        lambda **kw:client(transport=httpx.MockTransport(response),**kw))
    with delivery.MistralOCRStage(2,2) as stage:
        for i in range(2):
            stage.submit(i,f'{i}.png',bytes([i]),contract.OCR_PROFILE_ANNOTATED_PAGE)
        assert len(stage.collect())==2
    assert len(sent)==3 and sent.count(sent[0])==2
    assert all('bbox_annotation_format' in json.loads(r) for r in sent)


def test_native_large_stream_and_unlimited_geometry():
    doc = pymupdf.open()
    page = doc.new_page(width=500,height=500)
    xref = doc.get_new_xref()
    doc.update_object(xref,'<<>>')
    data = b'%'+b'0'*8_000_001+b'\n'+b'10 25 m 90 25 l S\n'*10001
    doc.update_stream(xref,data)
    page.set_contents(xref)
    native = pdf.inspect_native_pdf_pages(doc.tobytes(),dpi=200)
    m = native['page_profiles'][0]['raw_metrics']
    assert m['vector_route']=='heavy' and m['vector_summary_status']=='exact'
    assert m['vector_cluster_status']=='succeeded' and len(native['vector_line_segments'])==10001
    forms, dropped = pdf._form_xobject_inventory([(i,"X",0,(0,0,1,1)) for i in range(70)])
    assert len(forms)==70 and not dropped
    assert group_count({(0,0,10,10),(10,12,25,25),(45,45,50,50)})==2


def test_rapid_queue_collects_late_result_and_retries_failed_page(monkeypatch):
    jobs = rapid.CoordinateOCR()
    jobs.available = jobs.enabled = True
    count=Counter()
    def read(data, directory):
        i=data[0]
        count[i]+=1
        if i==0 and count[i]==1:
            raise ValueError('injected failure')
        if i==1:
            time.sleep(.01)
        return (20,20),[dict(source='rapid',text='3 200',confidence=.2,bbox={})]
    monkeypatch.setattr(rapid,'read_page_labels',read)
    monkeypatch.setattr(rapid,'_MAX_WAIT_SECONDS',.001)
    frames=[]
    for i in range(20):
        jobs.submit(i+1,bytes([i]))
        frames.append(dict(page_number=i+1,dimensions=dict(width=20,height=20)))
    labels,metrics=jobs.collect(frames)
    assert not labels and len(metrics["readings"])==20 and metrics["status"]=="complete"
    assert count[0]==2 and count[1]==1 and not jobs.skipped


def test_split_restore_and_numeric_forms():
    data = png((512,512))
    assert google.inline_size(data)==len(httpx.Request('POST',google.ENDPOINT,json=google._body(data)).content)
    windows = list(google.tiles(data,limit=google.inline_size(data)-1))
    assert len(windows)>=2
    mosaic=Image.new('RGB',(512,512),'black')
    for window,tile in windows:
        mosaic.paste(Image.open(BytesIO(tile)),window[:2])
    assert mosaic.tobytes()==Image.open(BytesIO(data)).tobytes()
    for value in ("2 800","2 800","2'800","١٢٫٥","Ø32","R25","18 мм","≈ 1 400","5′ 3″","−2.5","18±0,2"):
        assert fusion.numeric(value)
    assert not fusion.numeric('HPL')
    a,b=[dict(text=t,bbox=fusion.rectangle((x,0,x+8,12)),reading_id=str(i),direction_degrees=0)
         for i,(t,x) in enumerate([('2',0),('395',10)])]
    assert list(fusion._groups([a,b]))[0]['members']==['0','1']
    assert not list(fusion._groups([a,dict(b,paragraph=2)]))


def test_working_box_and_conflicting_direction():
    gray=np.full((60,80),255,dtype=np.uint8)
    gray[15:35,20:30]=0
    fit=working_box(gray,(20,15,30,35),1,0)
    assert fit['search'] and fit['pad']==2 and fit['box']==(18,13,32,37)
    assert working_box(gray,(0,0,5,5),0)['page_limited']
    assert working_box(gray,None,0)['box'] is None
    bounds=fusion.rectangle((32,18,51,30))
    google_read=dict(page_number=1,text='90',bbox=bounds,direction_degrees=0)
    rapid_read=dict(google_read,confidence=.99,reading_id='r')
    _, comparison=fusion.compare_page(1,png(),(200,120),{},[google_read],[rapid_read])
    assert not comparison['marks'] and comparison['unresolved']


def test_table_duplicate_words_never_inherit_parent_box():
    markup='<table><tr><td>600</td><td>600</td></tr></table>'
    table=dict(fusion.rectangle((0,0,200,50)),type="table",content=markup)
    page=dict(page_number=1,blocks=[table])
    assert all(c['bbox'] is None for c in detection_tables.table_cells(page,{}, {},[]))
    rows=[dict(page_number=1,text='600',reading_id=str(i),bbox=fusion.rectangle((x,10,x+20,30)))
          for i,x in enumerate([20,130])]
    cells=detection_tables.table_cells(page,{'google':rows},{},[])
    assert [c['bbox'] for c in cells]==[r['bbox'] for r in rows]


def test_identity_no_row_cutoffs():
    rows=[dict(page_number=1,text='field '+str(i)+' A'*160) for i in range(32)]
    data=identity._document_input({'evidence':{'text_blocks':rows},'pages':[dict(page_number=1,footer='Practice')]})
    assert len(data['ocr_rows'][1])==32 and len(data['ocr_rows'][1][-1])>240
    assert data['document_fields'][0]['text']=='Practice'


def test_five_source_markers_fail_closed():
    package=dict(pages=[dict(page_number=1,images=[{}],image_inventory_present=True)],
                 coordinate_ocr={'pages_completed':[1]},evidence={},
                 ocr_delivery={'attempts':[{'pages':[dict(page_number=1,outcome='succeeded',
                  image_sha256='x',profile='annotated_page_evidence')]}]})
    google=dict(provider_status='succeeded',response_ref='test',image_sha256='x')
    row=coverage.page_status(1,package,google,{'status':'complete'},False)
    assert len(row['sources'])==5 and row['sources']['mistral']=='partial' and not row['ready_to_save']
    package['pages'][0]['images']=[]
    row=coverage.page_status(1,package,google,{'status':'complete'},False)
    assert row['ready_to_save']
    primary=dict(ready_to_save=True,pages=[row])
    assert not coverage.saved_coverage(primary,False)['ocr_complete']
    assert coverage.saved_coverage(primary,True)['ocr_complete']


def test_standalone_image_retains_other_inputs_after_exhausted_mistral(monkeypatch):
    from concurrent.futures import Future
    from agents import ocr_rendering as rendering

    client = httpx.AsyncClient
    def failure(req):
        raise httpx.ReadTimeout("deadline",request=req)

    monkeypatch.setattr(delivery,'get_secret',lambda k,d=None:'local' if k=='MISTRAL_API_KEY' else d)
    monkeypatch.setattr(delivery.httpx,'AsyncClient',
                        lambda **kw:client(transport=httpx.MockTransport(failure),**kw))
    submitted = {}
    def submit(number, data):
        response = Future()
        response.set_result((dict(raster_size=(200,120),provider_status="succeeded",
                                  response_ref="test"),[]))
        submitted[number] = (data, response)

    class LocalReader:
        def submit(self,number,data):
            assert submitted[number][0]==data

        def collect(self,frames):
            assert frames[0]['dimensions']=={'width':200,'height':120}
            return [],dict(pages_completed=[1],readings=[])

        def cancel(self):
            pass

    monkeypatch.setattr(rendering,'CoordinateOCR',LocalReader)
    package = rendering.run_mistral_document_evidence_ocr(file_name="drawing.png",
        file_bytes=png(),bounded_delivery=True,on_rendered_page=submit)
    assert package["ocr_delivery"]["missing_pages"] == [1]
    assert not package["pages"] and package["status"] == "failed"
    primary = SimpleNamespace(page_count=1,file_name="drawing.png",inputs=submitted,
                              run_id="a",digest="d")
    coverage.primary_inputs(primary,package)
    flags = package["primary_ocr"]["pages"][0]
    assert flags["sources"] == dict(pdf_text="not_applicable",pdf_graphics="not_applicable",
                                  google="complete",rapidocr="complete",mistral="failed")
    assert not flags["ready_to_save"] and flags["compared"]


def test_original_retry_and_matching_readback():
    from unittest.mock import Mock
    from use_cases.rfq_processing import _save_original
    from use_cases.estimation_originals import load_estimation_original

    data = png()
    bucket = Mock()
    bucket.upload.side_effect = [TimeoutError(),None]
    bucket.download.side_effect = [FileNotFoundError(),data,b'!'+data[1:]]
    client = Mock()
    client.storage.from_.return_value = bucket
    stored = _save_original(client=client,company_id='local',file_name='test.png',file_bytes=data)
    assert bucket.upload.call_count == 2
    assert bucket.upload.call_args_list[0] == bucket.upload.call_args_list[1]
    assert load_estimation_original(client=client,company_id='local',stored=stored)==data
    with pytest.raises(RuntimeError,match='integrity'):
        load_estimation_original(client=client,company_id='local',stored=stored)


def test_aborted_render_accounts_for_every_expected_page(monkeypatch):
    from agents import ocr_comparison
    from use_cases import rfq_processing as rfq

    def broken(**kwargs):
        raise ValueError("render unavailable")

    monkeypatch.setattr(ocr_comparison, "get_secret", lambda *_: "")
    monkeypatch.setattr(rfq, "run_mistral_document_evidence_ocr", broken)
    comparison = ocr_comparison.OCRComparison.for_document(b"file", "test", "test.pdf", 2, None)
    package, downstream = rfq._run_optional_ocr(file_name="test.pdf",file_bytes=b"file",
                                                expected_page_count=2,comparison=comparison)
    assert not downstream and package["status"]=="failed"
    pages = package["primary_ocr"]["pages"]
    assert [p["page_number"] for p in pages]==[1,2]
    assert all(len(p["sources"])==5 and not p["ready_to_save"] for p in pages)
