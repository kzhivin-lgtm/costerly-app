import pymupdf
import pytest

from use_cases.proposal_pdf import (
    _contact_lines,
    build_proposal_pdf,
    proposal_download_name,
    proposal_signed_url,
)


def _snapshot():
    return {
        "rows": [
            {
                "name": "Display shelf",
                "quantity": 2,
                "self_cost_unit": 800,
                "sale_price_unit": 1200,
                "sale_price_total": 2400,
            }
        ],
        "project_costs": [
            {"object_key": "delivery", "name": "Delivery", "sale_price_unit": 72},
            {"object_key": "installation", "name": "Installation", "sale_price_unit": 240},
        ],
        "summary": {
            "project_price": 2712,
            "vat": 488.16,
            "total": 3200.16,
            "vat_percent": 18,
        },
    }


def test_proposal_omits_empty_contacts_and_self_cost():
    assert _contact_lines({"public_email": "office@example.com"}) == ["office@example.com"]

    payload = build_proposal_pdf(
        profile={"company_name": "Workshop"},
        project_name="Restaurant Deer",
        partner_name="Studio Tree",
        client_name="Restaurant Group",
        snapshot=_snapshot(),
    )

    assert payload.startswith(b"%PDF")
    with pymupdf.open(stream=payload, filetype="pdf") as document:
        text = "\n".join(page.get_text() for page in document)
    assert "Display Shelf" in text
    assert "Delivery" in text
    assert "Installation" in text
    assert "Project Total" in text
    assert "800" not in text


def test_proposal_production_time_uses_saved_working_days_without_changing_totals():
    snapshot=_snapshot()
    snapshot['production_time_working_days']=15
    payload=build_proposal_pdf(profile={'company_name':'Workshop'},project_name='A3',
                               partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=payload,filetype='pdf') as document:
        text='\n'.join(page.get_text() for page in document)
    assert 'Preliminary production time estimate: approximately 15 working days' in text.replace('\n',' ')
    assert 'Installation time is not included' in text.replace('\n',' ')
    assert 'Production lead time' not in text and 'Payment terms:' not in text
    assert snapshot['summary']['total']==3200.16


def test_proposal_supports_non_latin_project_names():
    payload = build_proposal_pdf(
        profile={"company_name": "Мастерская"},
        project_name="Ресторан Олень",
        partner_name="Бюро Ёлочка",
        client_name="Ресторанная группа",
        snapshot=_snapshot(),
    )
    with pymupdf.open(stream=payload, filetype="pdf") as document:
        text = "\n".join(page.get_text() for page in document)
    assert "Ресторан Олень" in text
    assert "Бюро Ёлочка" in text


def test_signed_proposal_url_accepts_supabase_response_spelling():
    class Bucket:
        def create_signed_url(self, path, expires_in, options=None):
            assert path == "company/project/version.pdf"
            assert expires_in == 3600
            assert options is None
            return {"signedURL": "https://signed.example/proposal.pdf"}

    class Storage:
        def from_(self, bucket):
            assert bucket == "project-proposals"
            return Bucket()

    class Client:
        storage = Storage()

    assert proposal_signed_url(Client(), "company/project/version.pdf") == (
        "https://signed.example/proposal.pdf"
    )


def test_proposal_download_name_uses_project_partner_and_version_number():
    assert proposal_download_name(
        project_name="Restaurant / Deer",
        partner_name="Studio Tree",
        version_number=2,
        approved_at="2026-11-27T13:00:00Z",
    ) == "Restaurant - Deer_Studio Tree_V2.pdf"


@pytest.mark.parametrize('project,partner,expected',[
    (None,None,'V1.pdf'),
    ('unknown','none','V1.pdf'),
    ('ADA',None,'ADA_V1.pdf'),
    (None,'Studio','Studio_V1.pdf'),
])
def test_download_name_omits_absent_metadata(project,partner,expected):
    assert proposal_download_name(project_name=project,partner_name=partner,
                                  version_number=1,approved_at='2026-11-27T13:00:00Z') == expected


def test_proposal_names_distinguish_objects_at_the_same_project_version():
    common = {'project_name': 'Workshop', 'partner_name': 'Studio', 'version_number': '1.2'}
    assert proposal_download_name(**common, objects=[{'name': 'wall shelf'}]) == 'Workshop_V1.2_Wall Shelf.pdf'
    assert proposal_download_name(**common, objects=[{'name': 'wardrobe'}]) == 'Workshop_V1.2_Wardrobe.pdf'
    assert proposal_download_name(**common, objects=[{'name': 'shelf / oak'}, {'name': 'MDF Cabinet'}]) == (
        'Workshop_V1.2_Shelf - Oak + MDF Cabinet.pdf'
    )
    names = [f'Shelf {n}' for n in range(40)]
    assert proposal_download_name(**common, objects=[{'name': name} for name in names]) == (
        'Workshop_V1.2_' + ' + '.join(names) + '.pdf'
    )


@pytest.mark.parametrize('project_present',[False,True])
@pytest.mark.parametrize('partner_present',[False,True])
@pytest.mark.parametrize('client_present',[False,True])
def test_pdf_omits_each_absent_metadata_field(project_present,partner_present,client_present):
    result=build_proposal_pdf(profile={},project_name='Named project' if project_present else 'unknown',
        partner_name='Named partner' if partner_present else None,
        client_name='Named client' if client_present else '',snapshot=_snapshot())
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        text='\n'.join(p.get_text() for p in pdf)
    assert ('Named project' in text) == project_present
    assert ('Partner: Named partner' in text) == partner_present
    assert ('Client: Named client' in text) == client_present
    assert 'Untitled project' not in text and 'Unknown Partner' not in text and 'unknown' not in text
    assert ('Partner:' in text) == partner_present
    assert ('Client:' in text) == client_present

@pytest.mark.parametrize('advance',[None,0,70,100])
def test_optional_payment_terms_preserve_financial_totals(advance):
    snapshot=_snapshot();snapshot['advance_payment_percent']=advance
    payload=build_proposal_pdf(profile={'company_name':'Workshop'},project_name='ADA',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=payload,filetype='pdf') as pdf:
        text='\n'.join(page.get_text() for page in pdf)
    assert 'Payment terms:' not in text
    if advance is None:assert 'Advance payment:' not in text
    else:assert f'Advance payment: {advance}%' in text
    assert snapshot['summary']['total']==3200.16

@pytest.mark.parametrize('advance',[-1,101,70.5,True])
def test_pdf_rejects_invalid_advance_payment(advance):
    snapshot=_snapshot();snapshot['advance_payment_percent']=advance
    with pytest.raises(ValueError):
        build_proposal_pdf(profile={},project_name='ADA',partner_name='',client_name='',snapshot=snapshot)


def test_branded_document_uses_native_text_requisites_frozen_version_and_date():
    snapshot=_snapshot()
    snapshot['document']={'issued_at':'2026-11-27T09:00:00Z'}
    snapshot['version_number']=3
    profile={'company_name':'DO NOT DUPLICATE HEADER','legal_name':'Workshop Ltd',
             'company_registration_number':'123456789','bank_name':'Saved bank',
             'account_number':'12345','facebook_url':'https://example.test/not-in-proposal'}
    snapshot['rows'][0]['materials']='plywood 18 mm fronts · LED · mirror'
    result=build_proposal_pdf(profile=profile,project_name='ADA',partner_name='Studio',client_name='Customer',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert len(pdf)==1
        text='\n'.join(p.get_text() for p in pdf)
        assert 'V3' in text and '27 November 2026' in text
        for expected in ['V3','123456789','Saved bank','12345','estimated with','plywood 18 mm fronts','Partner: Studio','Client: Customer','₪2 400']:
            assert expected in text
        assert 'DO NOT DUPLICATE HEADER' not in text
        assert 'Workshop Ltd' not in text
        assert 'facebook' not in text.lower()
        assert '\x00' not in text
        assert not pdf[0].get_images()
        pix=pdf[0].get_pixmap()
        assert pix.pixel(10,10)==(255,255,255)
        assert len(pdf[0].get_fonts())>1


def test_many_rows_and_long_mixed_names_preserve_every_object():
    snapshot=_snapshot()
    snapshot['rows']=[{**snapshot['rows'][0],'name':f'Object {i:02d} '+('cabinet with long description '*4)} for i in range(25)]
    result=build_proposal_pdf(profile={'legal_name_hebrew':'חברה בע״מ'},project_name='Проект шкаф',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert len(pdf)>1
        text='\n'.join(p.get_text() for p in pdf)
        for i in range(25):assert f'Object {i:02d}' in text
        assert 'Проект шкаф' in text
        assert text.count('Project Total')==1
        for page in pdf:
            for block in page.get_text('dict')['blocks']:
                if block['type']==0:
                    assert block['bbox'][3]<=842


def test_summary_on_its_own_page_does_not_repeat_an_empty_object_table():
    snapshot=_snapshot()
    snapshot['rows']=[{**snapshot['rows'][0],'name':f'Cabinet {i}'} for i in range(4)]
    snapshot['production_time_working_days']=15
    snapshot['advance_payment_percent']=70
    result=build_proposal_pdf(profile={},project_name='ADA',partner_name='Studio',client_name='Customer',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert len(pdf)>1
        last=pdf[-1].get_text()
        assert 'Project Total' in last
        assert 'QTY' not in last


def test_shared_webp_preview_is_embedded_without_rasterizing_the_page():
    from PIL import Image
    from io import BytesIO
    buffer=BytesIO();Image.new('RGB',(80,60),'white').save(buffer,format='WEBP')
    snapshot=_snapshot();snapshot['rows'][0]['object_key']='object-1'
    result=build_proposal_pdf(profile={},project_name='ADA',partner_name='',client_name='',snapshot=snapshot,
                              preview_bytes={'object-1':buffer.getvalue()})
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert pdf[0].get_images()
        assert 'Display Shelf' in pdf[0].get_text()
        for image in pdf[0].get_images():
            assert all(rect.get_area()<pdf[0].rect.get_area()*.1 for rect in pdf[0].get_image_rects(image[0]))


def test_pdf_logo_preserves_complete_wordmark_without_the_profile_preview_card():
    from pathlib import Path
    from PIL import Image
    from io import BytesIO
    from use_cases.company_logo import normalize_company_logo
    from use_cases.proposal_document import logo_image
    normalized=normalize_company_logo(Path('assets/brand/costelry_logo_full_cropped.svg').read_bytes())
    payload,size=logo_image(normalized.png_bytes)
    assert size[0]/size[1]>4
    result=build_proposal_pdf(profile={'company_name':'Duplicate name'},project_name='ADA',partner_name='',client_name='',snapshot=_snapshot(),logo_bytes=normalized.png_bytes)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        rect=pdf[0].get_image_rects(pdf[0].get_images()[0][0])[0]
        assert abs(rect.x0-51)<.01
        assert 'Duplicate name' not in pdf[0].get_text()


def test_owner_footer_revision_aligns_both_languages_and_omits_legal_name():
    snapshot=_snapshot();snapshot['production_time_working_days']=15;snapshot['advance_payment_percent']=70
    result=build_proposal_pdf(profile={'legal_name':'Do not print legal name','legal_name_hebrew':'לא להציג',
        'company_registration_number':'123456789','bank_name':'Saved bank'},
        project_name='ADA',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        page=pdf[0]
        spans=[span for block in page.get_text('dict')['blocks'] if block['type']==0
               for line in block['lines'] for span in line['spans']]
        text=page.get_text()
        assert 'Do not print legal name' not in text and 'לא להציג' not in text
        start=next(span['origin'][1] for span in spans if span['text'].startswith('Preliminary production time estimate:'))
        terms=[span for span in spans if span['origin'][1]>=start-.2 and abs(span['size']-8)<.1]
        assert terms
        grouped={}
        for span in terms:grouped.setdefault(round(span['origin'][1],1),[]).append(span)
        assert all(abs(max(span['bbox'][2] for span in line)-544)<2 for line in grouped.values())
        hebrew=[span for span in terms if any('א'<=char<='ת' for char in span['text'])]
        english=[span for span in terms if not any('א'<=char<='ת' for char in span['text'])]
        assert hebrew and english
        heading=[span for span in spans if 'הצעת' in span['text']]
        assert not heading
        english_bottom=max(span['bbox'][3] for span in english)
        assert min(span['bbox'][1] for span in hebrew)>english_bottom
        assert 'הובלה' in text and 'התקנה' in text
        assert 'Production lead time' not in text and 'Payment terms:' not in text
        lines=[item[1].y for path in page.get_drawings() for item in path['items']
               if item[0]=='l' and abs(item[1].x-51)<.01 and abs(item[2].x-544)<.01]
        footer=max(lines)
        registration=next(span for span in spans if span['text'].startswith('Company No.'))
        assert 0<registration['bbox'][1]-footer<11
        credit=next(span for span in spans if span['text']=='estimated with')
        assert abs(credit['bbox'][2]-544)<1.5
        assert credit['bbox'][3]<footer+18


@pytest.mark.parametrize('width,height',[(600,600),(1800,600),(3000,600),(600,1500)])
def test_profile_normalized_logos_fit_contact_height_left_aligned_without_overlap(width,height):
    from use_cases.company_logo import normalize_company_logo
    from use_cases.proposal_document import logo_image
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><rect width="{width}" height="{height}" fill="#8049c6"/></svg>'.encode()
    normalized=normalize_company_logo(svg)
    _,size=logo_image(normalized.png_bytes)
    result=build_proposal_pdf(profile={'address_street':'Herzl','address_house_number':'100','address_city':'Tel Aviv Jaffa','public_phone':'+972 53 425 4735','public_email':'contact@fixture.invalid','website_url':'company1.co.il'},project_name='A3',
        partner_name='',client_name='',snapshot=_snapshot(),logo_bytes=normalized.png_bytes)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        page=pdf[0];rect=page.get_image_rects(page.get_images()[0][0])[0]
        contacts=[page.search_for(value)[0] for value in ('Herzl 100','Tel Aviv Jaffa','+972 53 425 4735','contact@fixture.invalid','company1.co.il')]
        top=min(box.y0 for box in contacts);bottom=max(box.y1 for box in contacts)
        expected_height=min(bottom-top,235*size[1]/size[0])
        assert abs(rect.height-expected_height)<.01 and abs(rect.x0-51)<.01
        assert abs((rect.y0+rect.y1)/2-(top+bottom)/2)<.01
        assert rect.x1<=286.01 and rect.y0>=top-.01 and rect.y1<=bottom+.01
        assert abs(rect.width/rect.height-size[0]/size[1])<.001
        assert contacts and all((rect & box).is_empty for box in contacts)


def test_bilingual_terms_share_the_same_line_pitch():
    snapshot=_snapshot();snapshot['production_time_working_days']=14;snapshot['advance_payment_percent']=70
    result=build_proposal_pdf(profile={},project_name='ADA',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        spans=[span for block in pdf[0].get_text('dict')['blocks'] for line in block.get('lines',[]) for span in line['spans']]
        start=next(span['origin'][1] for span in spans if span['text'].startswith('Preliminary production time estimate:'))
        rows=sorted({round(span['origin'][1],2) for span in spans if span['origin'][1]>=start-.2 and abs(span['size']-8)<.1})
        text=pdf[0].get_text().replace('\n',' ')
    assert len(rows)==6
    pitches=[rows[i+1]-rows[i] for i in range(len(rows)-1)]
    assert max(pitches)-min(pitches)<.2,pitches
    assert all(abs(pitch-18)<.2 for pitch in pitches),pitches
    assert 'site. Installation time is not included' in text
    assert 'Installation time is not included.' not in text
    assert 'זמן ההתקנה אינו כלול.' not in text


@pytest.mark.parametrize('advance',[None,0,70,100])
def test_owner_terms_keep_three_explicit_rows_in_each_language(advance):
    snapshot=_snapshot();snapshot['production_time_working_days']=365;snapshot['advance_payment_percent']=advance
    result=build_proposal_pdf(profile={},project_name='',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        spans=[s for block in pdf[-1].get_text('dict')['blocks'] for line in block.get('lines',[]) for s in line['spans']]
        start=next(s['origin'][1] for s in spans if s['text']=='Preliminary production time estimate:')
        rows={}
        for span in spans:
            if span['origin'][1]>=start-.2 and abs(span['size']-8)<.1:
                rows.setdefault(round(span['origin'][1],1),[]).append(span)
        lines=list(rows.values())
        assert len(lines)==6
        assert ''.join(s['text'] for s in lines[0])=='Preliminary production time estimate:'
        assert 'approximately 365 working days' in ''.join(s['text'] for s in lines[1])
        assert ''.join(s['text'] for s in lines[2])=='until the items are ready for delivery to site. Installation time is not included'
        assert all(abs(max(s['bbox'][2] for s in row)-544)<2 for row in lines)
        for row in lines[3:]:assert any(any('א'<=c<='ת' for c in s['text']) for s in row)



@pytest.mark.parametrize('change',['price','partner','client','days','profile','source'])
def test_reopening_changed_inputs_cannot_restore_an_old_proposal_url(change):
    from copy import deepcopy
    from use_cases.proposal_pdf import load_estimate_proposal_url
    original=_snapshot()
    original.update(project_name='ADA',design_partner='Studio',client='Client',proposal_source={'settings':{'advance':70}})
    original['document']={'project':{'project_name':'ADA','design_partner':'Studio','client':'Client'},'profile':{'public_email':'old@example.test'}}
    current=deepcopy(original)
    if change=='price':current['rows'][0]['sale_price_unit']=999
    if change=='partner':current['design_partner']='New studio'
    if change=='client':current['client']='New client'
    if change=='days':current['production_time_working_days']=999
    if change=='source':current['proposal_source']['settings']['advance']=50
    class Query:
        def table(self,name):self.name=name;return self
        def select(self,*a):return self
        def eq(self,*a):return self
        def order(self,*a,**kw):return self
        def limit(self,*a):return self
        def execute(self):
            class Response:pass
            r=Response()
            r.data=([{'snapshot':original,'version_number':1,'proposal_pdf_path':'old.pdf'}]
                    if self.name=='project_versions' else [{'public_email':'new@example.test' if change=='profile' else 'old@example.test'}])
            return r
        @property
        def storage(self):raise AssertionError('A stale PDF must never be signed')
    assert load_estimate_proposal_url(client=Query(),company_id='c',estimate_id='e',current_data=current) is None


def test_unchanged_legacy_proposal_reopens_with_frozen_name_and_version():
    from copy import deepcopy
    from use_cases.proposal_pdf import load_estimate_proposal_url
    frozen=_snapshot();frozen['document']={'project':{'project_name':'Original','design_partner':'Studio'},'profile':{}}
    current=deepcopy(frozen);current.update(project_name='Original',design_partner='Studio',proposal_source={'new_receipt':True})
    current['rows'][0]['proposal_input_basis']='not captured by legacy snapshot'
    calls=[]
    class Query:
        def table(self,name):self.name=name;return self
        def select(self,*a):return self
        def eq(self,*a):calls.append(('eq',*a));return self
        def order(self,*a,**kw):calls.append(('order',a,kw));return self
        def limit(self,*a):return self
        def execute(self):
            class Response:pass
            r=Response();r.data=[{'snapshot':frozen,'version_number':2,'proposal_pdf_path':'original-v2.pdf'}] if self.name=='project_versions' else [{}]
            assert self.name!='rfq_runs','Use frozen metadata for an issued filename'
            return r
        @property
        def storage(self):return self
        def from_(self,bucket):assert bucket=='project-proposals';return self
        def create_signed_url(self,path,expiry,options):
            calls.append(('signed',path,options))
            return {'signedURL':'signed-v2.pdf'}
    assert load_estimate_proposal_url(client=Query(),company_id='c',estimate_id='e',current_data=current)=='signed-v2.pdf'
    assert ('eq','company_id','c') in calls and ('eq','estimate_id','e') in calls
    assert ('order',('version_number',),{'desc':True}) in calls
    assert ('signed','original-v2.pdf',{'download':'Original_V2_Display Shelf.pdf'}) in calls


@pytest.mark.parametrize('company',['c','foreign'])
def test_proposal_source_reuses_private_content_identity_and_checks_company(company):
    from use_cases.proposal_pdf import capture_proposal_source
    meta={'storage_ref':f'storage://rfq-estimation-originals/{company}/'+('a'*64)+'.pdf',
          'content_sha256':'a'*64,'size_bytes':100,'mime_type':'application/pdf'}
    calls=[]
    class Query:
        def table(self,name):assert name=='agent_usage_events';return self
        def select(self,*a):return self
        def eq(self,*a):calls.append(a);return self
        def in_(self,*a):return self
        def order(self,*a,**k):return self
        def execute(self):
            class Response:data=[{'raw_usage':{'estimation_original':meta}}]
            return Response()
    if company=='foreign':
        with pytest.raises(ValueError,match='does not belong'):
            capture_proposal_source(client=Query(),company_id='c',run_id='r',file_name='same-name.pdf')
    else:
        source=capture_proposal_source(client=Query(),company_id='c',run_id='r',file_name='same-name.pdf')
        assert source=={**meta,'file_name':'same-name.pdf'}
        assert ('company_id','c') in calls and ('run_id','r') in calls


def test_missing_legacy_source_stays_unknown_without_blocking_generation():
    from use_cases.proposal_pdf import capture_proposal_source
    class Query:
        def table(self,*a):return self
        def select(self,*a):return self
        def eq(self,*a):return self
        def in_(self,*a):return self
        def order(self,*a,**k):return self
        def execute(self):
            class Response:data=[{'raw_usage':'invalid legacy JSON'},{'raw_usage':{}}]
            return Response()
    assert capture_proposal_source(client=Query(),company_id='c',run_id='r',file_name='old.pdf') is None


def test_new_proposal_download_reads_small_basis_without_full_calculation():
    from use_cases.proposal_pdf import load_estimate_proposal_url
    from use_cases.proposal_basis import pricing_signature
    current=_snapshot();current['proposal_source']={'settings':{'vat_percent':18}}
    selections=[]
    class Query:
        def table(self,name):self.name=name;return self
        def select(self,columns):
            selections.append(columns)
            assert columns!='snapshot','Do not download the complete issued calculation for a link'
            return self
        def eq(self,*a):return self
        def order(self,*a,**k):return self
        def limit(self,*a):return self
        def execute(self):
            class Response:pass
            r=Response();r.data=([{'version_id':'v2','version_number':2,'proposal_pdf_path':'v2.pdf',
                                  'proposal_basis_sha256':pricing_signature(current),'project':{},'profile':{}}]
                                 if self.name=='project_versions' else [{}])
            return r
        @property
        def storage(self):return self
        def from_(self,*a):return self
        def create_signed_url(self,*a,**k):return {'signedURL':'download-v2'}
    assert load_estimate_proposal_url(client=Query(),company_id='c',estimate_id='e',current_data=current)=='download-v2'
    assert len(selections)==2


def test_frozen_pdf_date_uses_the_saved_local_timezone_at_midnight():
    snapshot=_snapshot();snapshot['version_number']=2
    snapshot['document']={'issued_at':'2026-11-27T22:30:00Z','timezone':'Asia/Jerusalem'}
    result=build_proposal_pdf(profile={},project_name='A3',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:text=pdf[0].get_text()
    assert '28 November 2026' in text and 'V2' in text


@pytest.mark.parametrize('object_count',[2,3])
@pytest.mark.parametrize('metadata',[False,True])
def test_compact_a4_keeps_ordinary_objects_totals_and_full_terms_together(object_count,metadata):
    from use_cases.company_logo import normalize_company_logo
    # Normal and extreme artwork stay left-aligned within the contact-height
    # area; the existing aspect/overlap test covers the other logo proportions.
    logo=normalize_company_logo(b'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="200"><rect width="600" height="200" fill="#8049c6"/></svg>')
    snapshot=_snapshot()
    snapshot['production_time_working_days']=15
    snapshot['advance_payment_percent']=70
    snapshot['rows']=[
        {'name':'Vanity unit','quantity':1,'sale_price_unit':10597,'sale_price_total':10597,
         'materials':'Plywood 18 mm fronts · LED · Mirror'},
        {'name':'Corner display cabinet','quantity':1,'sale_price_unit':32337,'sale_price_total':32337,
         'materials':'Plywood 18 mm fronts · LED · Mirror · Glass boxes'},
    ]
    if object_count==3:
        snapshot['rows'].append({'name':'Display shelf','quantity':1,'sale_price_unit':1200,
                                'sale_price_total':1200,'materials':'Plywood 18 mm fronts · LED · Mirror'})
    profile={'address_street':'Herzl','address_house_number':'100','address_city':'Tel Aviv Jaffa',
             'address_postal_code':'6608089','public_phone':'+972 53 425 4735',
             'public_email':'hello@company1.co.il','website_url':'company1.co.il',
             'company_registration_number':'337791438','bank_name':'Discount','bank_number':'012',
             'branch_number':'077','account_number':'19099735','iban':'IL839999990000000000001','swift':'TESTILITXXX'}
    result=build_proposal_pdf(profile=profile,project_name='Adda',
        partner_name='Studio' if metadata else '',client_name='Customer' if metadata else '',
        snapshot=snapshot,logo_bytes=logo.png_bytes)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert len(pdf)==1,'Ordinary three-object quotes, including optional short metadata, fit A4'
        page=pdf[0];text=page.get_text()
        assert tuple(page.rect)==(0,0,595,842)
        for row in snapshot['rows']:
            from use_cases.object_names import object_display_name
            assert object_display_name(row['name']) in text
        for value in ['Delivery','Installation','Project Price','VAT 18%','Project Total',
                      'Preliminary production time estimate:','approximately 15 working days',
                      '70% advance payment','Installation time is not included','הערכה ראשונית','ההתקנה']:
            assert value in text
        assert 'Prices in ILS' not in text
        # Rendering still prints the frozen values; layout must not recompute finances.
        assert '₪2 712' in text and '₪488' in text and '₪3 200' in text
        if metadata:assert 'Partner: Studio' in text and 'Client: Customer' in text
        spans=[span for block in page.get_text('dict')['blocks'] for line in block.get('lines',[]) for span in line['spans']]
        terms_start=next(s['origin'][1] for s in spans if s['text']=='Preliminary production time estimate:')
        terms=[s for s in spans if s['origin'][1]>=terms_start-.2 and abs(s['size']-8)<.1]
        assert len({round(s['origin'][1],1) for s in terms})==6
        assert max(s['bbox'][3] for s in terms)<708,'Terms do not collide with the footer reserve'


def test_every_proposal_page_has_opaque_white_paper_and_native_content():
    snapshot=_snapshot();snapshot['production_time_working_days']=15;snapshot['advance_payment_percent']=70
    snapshot['rows']=[{**snapshot['rows'][0],'name':f'Cabinet {i}'} for i in range(12)]
    result=build_proposal_pdf(profile={},project_name='Adda',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert len(pdf)>1
        for page in pdf:
            assert any(p['fill']==(1,1,1) and p['fill_opacity']==1 and
                       p['rect'].contains(page.rect) for p in page.get_drawings())
            pix=page.get_pixmap(alpha=False)
            for x in (10,30,565,585):
                for y in (10,100,300,500,700,830):
                    assert pix.pixel(x,y)==(255,255,255)
            assert page.get_text().strip(),'The page remains native selectable text'
            assert all(info['bbox'][2]-info['bbox'][0]<page.rect.width*.9
                       for info in page.get_image_info()),'No full-page raster background'
            assert 'Prices in ILS' not in page.get_text()
        # A larger document may continue, but totals and every EN/HE term stay together.
        pages_with_total=[p for p in pdf if 'Project Total' in p.get_text()]
        assert len(pages_with_total)==1
        text=pages_with_total[0].get_text()
        assert 'Preliminary production time estimate:' in text and 'הערכה ראשונית' in text
        assert 'Installation time is not included' in text and 'ההתקנה' in text


def test_approved_pdf_title_palette_rules_and_narrow_currency_copy():
    snapshot=_snapshot();snapshot['production_time_working_days']=15;snapshot['advance_payment_percent']=70
    result=build_proposal_pdf(profile={'address_street':'Herzl','address_house_number':'100',
        'public_email':'office@example.com','website_url':'example.com'},project_name='Adda',
        partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=result,filetype='pdf') as pdf:
        assert len(pdf)==1
        page=pdf[0];text=page.get_text()
        assert 'Commercial Proposal: Adda' in text and 'DESCRIPTION' not in text
        spans=[s for b in page.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans']]
        colored=[s for s in spans if s['text'].strip() and s['color']!=0]
        assert colored[0]['text']=='Adda'
        assert ''.join(s['text'] for s in colored[1:])=='₪3200'
        assert all(s['color']==0x7e47c4 and 'SemiBold' in s['font'] for s in colored)
        assert all(s['color'] in (0,0x7e47c4) for s in spans)
        assert '₪1\u202f200' in text and '₪2\u202f400' in text
        assert '₪2\u202f712' in text and '₪3\u202f200' in text
        chars=[c for b in page.get_text('rawdict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] for c in s['chars']]
        widths=sorted(round(c['bbox'][2]-c['bbox'][0],2) for c in chars if c['c']=='\u202f')
        assert widths==[3.6,3.6,6.0,6.0],widths
        contact_bottom=max(page.search_for(value)[0].y1 for value in ('Herzl 100','office@example.com','example.com'))
        drawings=page.get_drawings()
        rules=[item for p in drawings for item in p['items'] if item[0]=='l' and abs(item[1].x-51)<.1 and abs(item[2].x-544)<.1]
        assert not any(abs(item[1].y-contact_bottom-14)<.1 for item in rules)
        assert all(p['color'] is None or max(p['color'])-min(p['color'])<.0001 for p in drawings)
        assert all(p['width']<=.401 for p in drawings if p['color'] is not None)
        assert any(p['fill'] and abs(p['fill'][0]-126/255)<.001 and abs(p['fill'][1]-71/255)<.001
                   and p['rect'].y0>700 for p in drawings),'The complete footer brand retains its original purple'


@pytest.mark.parametrize('failure',['summary','pdf','reference',None])
def test_paired_publication_has_no_ready_reference_before_both_uploads(monkeypatch,failure):
    from types import SimpleNamespace
    from use_cases.proposal_pdf import publish_proposal_pdf
    from use_cases.proposal_summary import SUMMARY_TEMPLATE
    calls=[]
    class Client:
        storage=None
        def from_(self,bucket):assert bucket=='project-proposals';return self
        def upload(self,path,payload,file_options):
            kind='summary' if path.endswith('.xlsx') else 'pdf';calls.append(kind)
            if failure==kind:raise RuntimeError(kind+' unavailable')
            assert payload==({'summary':b'PK frozen','pdf':b'%PDF frozen'}[kind])
            assert file_options['upsert']=='false','Neither issued document may be overwritten'
        def table(self,name):assert name=='project_versions';return self
        def update(self,value):
            assert calls==['summary','pdf'];calls.append('reference');return self
        def eq(self,*args):return self
        def execute(self):return SimpleNamespace(data=[] if failure=='reference' else [{}])
    client=Client();client.storage=client
    monkeypatch.setattr('use_cases.proposal_pdf.build_proposal_pdf',lambda **_:b'%PDF frozen')
    monkeypatch.setattr('use_cases.proposal_summary.build_summary_xlsx',lambda **_:b'PK frozen')
    kwargs=dict(client=client,company_id='c',project_id='p',version_id='v',run_id='r',
                snapshot={'document':{'company_id':'c','run_id':'r','summary_template':SUMMARY_TEMPLATE}})
    if failure:
        with pytest.raises(RuntimeError):publish_proposal_pdf(**kwargs)
    else:assert publish_proposal_pdf(**kwargs)=='c/p/v.pdf'
    assert calls=={'summary':['summary'],'pdf':['summary','pdf'],
                   'reference':['summary','pdf','reference'],None:['summary','pdf','reference']}[failure]


@pytest.mark.parametrize('code,status,accepted',[
    ('Duplicate',409,True),('ResourceAlreadyExists',400,True),('AccessDenied',403,False),
    ('InvalidMimeType',400,False),('Duplicate',500,False),
])
def test_retry_retains_first_summary_and_does_not_hide_other_storage_errors(monkeypatch,code,status,accepted):
    from types import SimpleNamespace
    from storage3.exceptions import StorageApiError
    from use_cases.proposal_pdf import publish_proposal_pdf
    from use_cases.proposal_summary import SUMMARY_TEMPLATE
    class Client:
        def __init__(self):self.storage=self;self.pdf_uploads=0;self.references=0
        def from_(self,*args):return self
        def upload(self,path,payload,file_options):
            if path.endswith('.xlsx'):
                assert file_options['upsert']=='false'
                raise StorageApiError('stored bytes remain',code,status)
            self.pdf_uploads+=1
        def table(self,*args):return self
        def update(self,*args):self.references+=1;return self
        def eq(self,*args):return self
        def execute(self):return SimpleNamespace(data=[{}])
    client=Client()
    monkeypatch.setattr('use_cases.proposal_pdf.build_proposal_pdf',lambda **_:b'%PDF')
    monkeypatch.setattr('use_cases.proposal_summary.build_summary_xlsx',lambda **_:b'PK')
    kwargs=dict(client=client,company_id='c',project_id='p',version_id='v',run_id='r',
                snapshot={'document':{'company_id':'c','run_id':'r','summary_template':SUMMARY_TEMPLATE}})
    if accepted:
        assert publish_proposal_pdf(**kwargs)=='c/p/v.pdf'
        assert client.pdf_uploads==client.references==1
    else:
        with pytest.raises(StorageApiError):publish_proposal_pdf(**kwargs)
        assert client.pdf_uploads==client.references==0


@pytest.mark.parametrize('path',['c/p/v.pdf','another/p/v.pdf'])
def test_new_pair_uses_frozen_project_version_filenames_and_rejects_foreign_path(path):
    from types import SimpleNamespace
    from use_cases.proposal_pdf import load_estimate_proposal_urls
    from use_cases.proposal_summary import SUMMARY_TEMPLATE
    class Client:
        def __init__(self):self.storage=self;self.names=[]
        def table(self,name):assert name=='project_versions';return self
        def select(self,columns):assert columns!='snapshot';return self
        def eq(self,*args):return self
        def order(self,*args,**kwargs):return self
        def limit(self,*args):return self
        def execute(self):return SimpleNamespace(data=[{
            'project_id':'p','version_id':'v','version_number':3,'proposal_pdf_path':path,
            'summary_template':SUMMARY_TEMPLATE,'project':{'project_name':'ADA','design_partner':'Studio'},
            'objects':[{'name':'corner cabinet'}],
        }])
        def from_(self,*args):return self
        def create_signed_url(self,path,expiry,options):
            self.names.append(options['download']);return {'signedURL':'signed/'+path}
    client=Client();result=load_estimate_proposal_urls(client=client,company_id='c',estimate_id='e')
    if path.startswith('c/'):
        assert result=={'proposal_pdf_url':'signed/c/p/v.pdf','proposal_summary_url':'signed/c/p/v.xlsx'}
        assert client.names==['ADA_V3_Corner Cabinet.pdf','ADA_V3_Summary.xlsx']
    else:assert result=={} and client.names==[]


def test_partial_pair_retry_keeps_both_first_uploaded_files(monkeypatch):
    from types import SimpleNamespace
    from storage3.exceptions import StorageApiError
    from use_cases.proposal_pdf import publish_proposal_pdf
    from use_cases.proposal_summary import SUMMARY_TEMPLATE
    class Client:
        def __init__(self):self.storage=self;self.files={};self.accept_reference=False
        def from_(self,*args):return self
        def upload(self,path,payload,file_options):
            assert file_options['upsert']=='false'
            if path in self.files:raise StorageApiError('exists','Duplicate',409)
            self.files[path]=payload
        def table(self,*args):return self
        def update(self,*args):return self
        def eq(self,*args):return self
        def execute(self):return SimpleNamespace(data=[{}] if self.accept_reference else [])
    client=Client();render_number=[0]
    def pdf(**kwargs):render_number[0]+=1;return f'%PDF render {render_number[0]}'.encode()
    monkeypatch.setattr('use_cases.proposal_pdf.build_proposal_pdf',pdf)
    monkeypatch.setattr('use_cases.proposal_summary.build_summary_xlsx',lambda **_:f'PK render {render_number[0]}'.encode())
    kwargs=dict(client=client,company_id='c',project_id='p',version_id='v',run_id='r',
                snapshot={'document':{'company_id':'c','run_id':'r','summary_template':SUMMARY_TEMPLATE}})
    with pytest.raises(RuntimeError,match='reference'):publish_proposal_pdf(**kwargs)
    first=dict(client.files);client.accept_reference=True
    assert publish_proposal_pdf(**kwargs)=='c/p/v.pdf'
    assert render_number[0]==2 and client.files==first


def test_subversion_survives_pdf_heading_and_download_name():
    snapshot=_snapshot();snapshot['version_number']='4.2'
    payload=build_proposal_pdf(profile={'company_name':'Workshop'},project_name='Adda',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=payload,filetype='pdf') as document:
        text='\n'.join(page.get_text() for page in document)
    assert 'V4.2' in text
    assert 'V4.2' in proposal_download_name(project_name='Adda',partner_name='',version_number='4.2')


def test_v512_quote_and_interface_share_exact_totals_and_public_contact_links():
    from copy import deepcopy
    from ui.objects_pricing import _money
    snapshot=_snapshot()
    snapshot['rows']=[{'name':'vanity unit','quantity':1,'sale_price_unit':9503.47,'sale_price_total':9503.47},
        {'name':'corner display cabinet','quantity':1,'sale_price_unit':32097.71,'sale_price_total':32097.71}]
    snapshot['project_costs']=[{'object_key':'delivery','name':'Delivery','sale_price_unit':4160.12},
        {'object_key':'installation','name':'Installation','sale_price_unit':6240.18}]
    snapshot['summary']={'project_price':52001.48,'vat':9360.27,'total':61361.75,'vat_percent':18}
    profile={'facebook_url':'facebook.com/company','linkedin_url':'linkedin.com/company/test',
        'instagram_url':'instagram.com/company','google_maps_url':'maps.app.goo.gl/CompanyPlace',
        'waze_url':'waze.com/ul?ll=32.08,34.78&navigate=yes','website_url':'company.example'}
    before=deepcopy(snapshot)
    payload=build_proposal_pdf(profile=profile,project_name='Adda',partner_name='',client_name='',snapshot=snapshot)
    with pymupdf.open(stream=payload,filetype='pdf') as pdf:
        text='\n'.join(p.get_text() for p in pdf)
        assert _money(snapshot['summary']['total'])=='₪61\u202f362'
        assert _money(snapshot['summary']['total']) in text
        assert 'Vanity Unit' in text and 'Corner Display' in text
        links=[link['uri'] for page in pdf for link in page.get_links() if 'uri' in link]
        for field,url in profile.items():
            assert 'https://'+url in links
        assert len(pdf)==1
    assert snapshot==before


def test_contact_icons_are_uniform_grayscale_smaller_and_spaced_below_website():
    from io import BytesIO
    from PIL import Image
    from use_cases.proposal_document import contact_icon
    labels=['instagram','facebook','linkedin','waze','google-maps']
    bounds=[]
    for label in labels:
        image=Image.open(BytesIO(contact_icon(label+'.png'))).convert('RGBA')
        assert image.size==(128,128)
        assert all(r==g==b for r,g,b,a in image.getdata() if a)
        bounds.append(max(image.getchannel('A').getbbox()[2]-image.getchannel('A').getbbox()[0],
                          image.getchannel('A').getbbox()[3]-image.getchannel('A').getbbox()[1]))
    assert len(set(bounds))==1 and bounds[0]==120
    profile={'website_url':'example.com','public_phone':'+972504267740','instagram_url':'instagram.com/company',
        'facebook_url':'facebook.com/company','linkedin_url':'linkedin.com/company/test',
        'waze_url':'waze.com/ul?ll=32.08,34.78','google_maps_url':'maps.app.goo.gl/Place'}
    payload=build_proposal_pdf(profile=profile,project_name='Adda',partner_name='',client_name='',snapshot=_snapshot())
    with pymupdf.open(stream=payload,filetype='pdf') as pdf:
        page=pdf[0];text=page.get_text()
        assert '+972 50 426 7740' in text and '+972504267740' not in text
        links=[l for l in page.get_links() if l.get('uri')!='https://example.com']
        assert len(links)==5
        assert all(abs(l['from'].width-12)<.01 and abs(l['from'].height-12)<.01 for l in links)
        website=page.search_for('example.com')[0]
        assert all(l['from'].y0-website.y1>=7 for l in links)
        assert max(l['from'].y0 for l in links)==min(l['from'].y0 for l in links)
