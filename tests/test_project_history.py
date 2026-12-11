import pytest
from copy import deepcopy
from urllib.parse import parse_qs,urlsplit

from screens.projects import _price_breakdown, _projects_table
from use_cases.projects import load_projects_workspace


def sample():
    return {
        'organizations':[{'company_id':'c','organization_id':'partner','name':'Studio','is_partner':True}],
        'projects':[{'company_id':'c','project_id':'p','name':'Current project','partner_organization_id':'partner'}],
        'files':[{'company_id':'c','project_id':'p','file_id':'file-a','file_name':'Drawing.pdf','content_sha256':'a'*64},
                 {'company_id':'c','project_id':'p','file_id':'file-b','file_name':'Drawing.pdf','content_sha256':'b'*64}],
        'clients':[],
        'versions':[
            {'company_id':'c','project_id':'p','source_file_id':'file-a' if n<3 else 'file-b',
             'estimate_id':'estimate-a' if n<3 else 'estimate-b','version_id':f'v{n}','version_number':n,
             'approved_at':'2026-11-27T10:00:00Z','summary':{'total':n*100},
             'proposal_pdf_path':f'c/p/v{n}.pdf','proposal_pdf_url':f'https://example.invalid/v{n}.pdf',
             'project_metadata':{'project_name':'Frozen project','design_partner':'Saved partner'},
             'objects':[{'name':'Chair','quantity':n,'sale_price_unit':100,'sale_price_total':n*100}]}
            for n in [1,2,3]],
    }


def test_history_keeps_distinct_source_files_without_an_extra_calculation_level():
    data=sample();html=_projects_table(data)
    assert html.count('class="projects-file"')==2
    assert 'class="projects-calculation"' not in html
    assert html.count('class="projects-version projects-version-leaf"')==3
    assert html.count('class="projects-objects"')==3
    assert 'data-source-file-id="file-a"' in html and 'data-source-file-id="file-b"' in html
    assert 'V1' in html and 'V2' in html and 'V3' in html
    assert html.count('Drawing.pdf')==2


def test_project_row_contains_identity_and_optional_client_only():
    data = sample()
    assert 'projects-client' not in _projects_table(data)
    data['projects'][0]['client_organization_id'] = 'buyer'
    data['clients'].append({'organization_id': 'buyer', 'name': 'Customer & Co'})
    html = _projects_table(data)
    root = html.split('class="projects-project-row"', 1)[1].split('</summary>', 1)[0]
    assert '<bdi>Current project</bdi> <bdi class="projects-client">(Customer &amp; Co)</bdi>' in root
    assert 'projects-project-head' not in html
    assert 'projects-total' not in root and 'projects-pdf-link' not in root and '2026' not in root
    assert html.count('class="projects-total"') == len(data['versions'])


def test_version_row_keeps_local_time_in_compact_format_and_emphasizes_object_name():
    data = sample()
    data['versions'][0].update(approved_at='2026-12-10T23:34:00Z', timezone='Asia/Jerusalem')
    html = _projects_table(data)
    assert '<span class="projects-version-date">11.12.26 01:34</span>' in html
    assert 'class="projects-object-name">Chair</th>' in html


def test_optional_partner_has_unknown_display_group_without_inventing_source_metadata():
    data=sample();data['organizations']=[];data['projects'][0]['partner_organization_id']=None
    data['projects'][0]['name']=None;data['files']=[]
    for version in data['versions']:version['source_file_id']=None
    html=_projects_table(data)
    assert 'projects-project-row' in html and 'V1' in html
    assert 'data-partner-id="unknown"' in html and '>Unknown</span>' in html
    assert 'projects-file' not in html and 'Untitled' not in html
    assert data['organizations'] == [] and data['projects'][0]['partner_organization_id'] is None
    assert 'projects-empty' not in html


def test_history_escapes_names_and_rejects_active_url_schemes():
    data=sample();data['versions'][0]['objects'][0]['name']='<img src=x onerror=alert(1)>'
    data['versions'][0]['proposal_pdf_url']='javascript:alert(1)'
    data['versions'][0]['proposal_summary_url']='javascript:alert(2)'
    html=_projects_table(data)
    assert '<img' not in html.casefold() and '&lt;img' in html.casefold() and 'javascript:' not in html


@pytest.mark.parametrize('paired',[False,True])
def test_workspace_reads_every_page_and_batch_signs_all_versions_with_frozen_names(monkeypatch,paired):
    data=sample();tables={'organizations':data['organizations'],'project_history_projects':data['projects'],
                         'project_files':data['files'],'project_history_visible':data['versions']}
    tables['project_history_visible'].append({**deepcopy(data['versions'][0]),'version_id':'bad','proposal_pdf_path':'foreign/p/bad.pdf'})
    if paired:
        from use_cases.proposal_summary import SUMMARY_TEMPLATE
        for version in tables['project_history_visible']:version['summary_template']=SUMMARY_TEMPLATE
    reads=[];signs=[]
    class Query:
        def __init__(self,name):self.name=name;self.start=0;self.filters={}
        def select(self,columns,**kwargs):
            assert 'snapshot,' not in columns and columns!='*'
            return self
        def eq(self,key,value):self.filters[key]=value;return self
        def is_(self,key,value):assert (key,value)==('deleted_at','null');return self
        def order(self,*a):return self
        def range(self,start,end):self.start=start;return self
        def execute(self):
            assert self.filters=={'company_id':'c'}
            reads.append((self.name,self.start))
            class Response:pass
            r=Response();r.count=len(tables[self.name]);r.data=deepcopy(tables[self.name][self.start:self.start+2]);return r
    class Storage:
        def from_(self,bucket):assert bucket=='project-proposals';return self
        def create_signed_urls(self,paths,expiry):
            signs.append(paths);assert expiry==3600
            return [{'path':path,'signedURL':'https://example.invalid/'+path+'?token=test'} for path in paths]
    class Client:
        storage=Storage()
        def table(self,name):return Query(name)
    monkeypatch.setattr('use_cases.projects.get_supabase_client',Client)
    result=load_projects_workspace('c')
    assert len(result['versions'])==4 and len(result['files'])==2
    assert ('project_history_visible',2) in reads
    assert len(signs)==1 and len(signs[0])==(6 if paired else 3)
    for version in result['versions']:
        if version['version_id']=='bad':assert version['proposal_pdf_url'] is None;continue
        query=parse_qs(urlsplit(version['proposal_pdf_url']).query)
        expected=f"Frozen project_V{version['version_number']}"
        assert query['download']==[expected+'_Chair.pdf']
        assert '2026-' not in query['download'][0]
        if paired:
            summary=parse_qs(urlsplit(version['proposal_summary_url']).query)
            assert summary['download']==[expected+'_Summary.xlsx']
        else:assert version['proposal_summary_url'] is None
    assert _projects_table(result).count('aria-label="Summary XLS"')==(3 if paired else 0)


def test_partner_groups_isolate_owned_null_and_orphan_projects_without_mutating_data():
    from html.parser import HTMLParser
    data=sample()
    data['organizations'].append({'organization_id':'other','name':'Other studio'})
    data['projects'] += [
        {'project_id':'q','name':'Other project','partner_organization_id':'other'},
        {'project_id':'null','name':'No partner','partner_organization_id':None},
        {'project_id':'orphan','name':'Unavailable partner','partner_organization_id':'missing'},
    ]
    data['versions'] += [{**data['versions'][0], 'project_id': key, 'version_id': f'{key}-version',
                          'source_file_id': None} for key in ('q', 'null', 'orphan')]
    before=deepcopy(data)
    class Groups(HTMLParser):
        def __init__(self):super().__init__();self.stack=[];self.groups={}
        def handle_starttag(self,tag,attrs):
            if tag!='details':return
            attrs=dict(attrs)
            self.stack.append(attrs)
            if attrs.get('class')=='projects-partner':self.groups[attrs['data-partner-id']]=[]
            if attrs.get('class')=='projects-project':
                partner=next(a['data-partner-id'] for a in reversed(self.stack) if a.get('class')=='projects-partner')
                self.groups[partner].append(attrs['data-project-id'])
        def handle_endtag(self,tag):
            if tag=='details':self.stack.pop()
    parser=Groups();parser.feed(_projects_table(data))
    assert parser.groups=={'partner':['p'],'other':['q'],'unknown':['null','orphan']}
    assert data==before


def test_empty_projects_and_their_partner_groups_are_hidden():
    data = sample()
    data['projects'].append({'project_id': 'no-versions', 'name': 'Archived project', 'partner_organization_id': None})
    assert 'Archived project' not in _projects_table(data)
    assert 'data-partner-id="unknown"' not in _projects_table(data)
    data['projects'][0]['partner_organization_id'] = None
    assert 'data-partner-id="unknown"' in _projects_table(data)
    data['versions'].clear()
    assert 'projects-empty' in _projects_table(data)
    assert 'data-partner-id=' not in _projects_table(data)
    assert len(data['projects']) == 2


def test_historical_revision_and_base_render_at_the_same_level():
    data=sample()
    data['versions'][1].update(base_version_id='v1',revision_number=1,version_display_number='1.1')
    before=deepcopy(data)
    html=_projects_table(data)
    assert '<div class="projects-version projects-version-leaf" data-version-number="1" data-version-id="v1">' in html
    assert 'projects-subversions' not in html
    assert '<div class="projects-version projects-version-leaf" data-version-number="1.1" data-version-id="v2">' in html
    assert '<div class="projects-version projects-version-leaf" data-version-number="3" data-version-id="v3">' in html
    assert html.count('Open Project')==3
    assert html.count('Delete Estimate')==3
    assert html.count('class="projects-file"')==2
    assert data==before


def test_a_single_source_file_still_retains_the_file_level():
    data=sample();data['files']=data['files'][:1]
    data['versions']=data['versions'][:2]
    html=_projects_table(data)
    assert html.count('class="projects-file"')==1
    assert 'data-source-file-id="file-a"' in html and 'Drawing.pdf' in html
    assert 'projects-calculation' not in html


def test_combined_history_reuses_the_collapsed_file_group_and_prices():
    data = sample()
    name = 'Furniture 2.pdf + Furniture.pdf'
    data['versions'].append({
        **data['versions'][0], 'version_id': 'combined', 'source_file_id': None,
        'combined_name': name, 'file_ids': ['file-a','file-b'], 'version_number': 4, 'summary': {'total': 25561},
        'objects': [{'name': 'Wardrobe', 'quantity': 1, 'sale_price_unit': 4137, 'sale_price_total': 4137}],
    })
    html = _projects_table(data)
    group = ('<details class="projects-file" name="projects-files-p"><summary data-projects-disclosure>'
             '<span class="projects-file-name" data-disclosure-title><span>' + name + '</span>')
    assert html.index('data-source-file-id="file-b"') < html.index(group)
    body = html.split(group, 1)[1].split('</table>', 1)[0]
    assert 'data-version-id="combined"' in body and '<table class="projects-objects">' in body
    header, opened = body.split('<div class="projects-version-list">', 1)
    assert '₪25\u00a0561' in header and 'data-menu-version="combined"' in header
    assert '₪4\u00a0137' in opened and 'projects-version-meta' not in opened
    assert 'class="projects-combine-choice" type="checkbox" disabled' in body
    assert 'data-file-ids="[&quot;file-a&quot;, &quot;file-b&quot;]"' in body


def test_project_client_list_keeps_distinct_names_and_collapses_one_letter_edits():
    data = sample()
    data['projects'][0]['client_name'] = 'Company Office'
    data['versions'][0]['issued_client'] = 'Company Office'
    data['versions'][1]['project_metadata']['client'] = 'Company Off'
    data['versions'][2]['project_metadata']['client'] = 'company  OficE'
    html = _projects_table(data)
    assert '(Company Office / Company Off)' in html
    assert 'OficE' not in html


@pytest.mark.parametrize('percent,net,vat,total', [
    (None, 0, 306, 2006),
    (3, 51, 315.18, 2066.18),
    (20, 340, 367.2, 2407.2),
])
def test_breakdown_uses_frozen_arch_percent_and_net_amount(percent, net, vat, total):
    version = {
        'architectural_percent': percent,
        'summary': {'vat': vat, 'total': total, 'architectural_items_net': net * .8,
                    'architectural_installation_net': net * .2},
        'project_costs': [{'object_key': 'delivery', 'sale_price_unit': 600},
                          {'object_key': 'installation', 'sale_price_unit': 100}],
    }
    result = _price_breakdown(version)
    assert f'<dt>Arch {percent or 0}%</dt><dd>₪{net}</dd>' in result
    assert '<dt>Delivery</dt><dd>₪600</dd>' in result
    assert '<dt>Installation</dt><dd>₪100</dd>' in result
    assert f'<dt>VAT</dt><dd>₪{vat:,.0f}</dd>' in result
    formatted_total = f'{total:,.0f}'.replace(',', '\u00a0')
    assert f'<dt>Total incl. VAT</dt><dd>₪{formatted_total}</dd>' in result


def test_table_omits_material_caption_and_uses_unit_and_total_excluding_vat():
    data = sample()
    data['versions'][0]['objects'][0]['materials'] = 'Visible panels: MDF'
    html = _projects_table(data)
    assert 'Visible panels' not in html
    assert 'Unit price excl. VAT</th>' in html
    assert 'Total excl. VAT</th>' in html


def test_restore_uses_selected_frozen_preview_and_copies_only_after_ownership(monkeypatch):
    from types import SimpleNamespace
    from use_cases import project_version_restore as restore
    version_id='11111111-1111-4111-8111-111111111111';request='a'*32
    old='storage://rfq-estimation-evidence/c/run-old/object-1/issued.webp'
    snapshot={'calculation':{'estimate':{'company_id':'c'},'objects':[{'object_id':'object-1'}],'lines':[]},
              'file_review':{'objects':[{'object_id':'object-1','evidence_page_refs':[{'preview_ref':old.replace('issued','later')}]}]},
              'document':{'previews':{'object-1':old}}}
    copies=[];rpc=[];owner={'allowed':True}
    class Client:
        def table(self,name):assert name=='project_versions';self.filters={};return self
        def select(self,_):return self
        def eq(self,k,v):self.filters[k]=v;return self
        def limit(self,_):return self
        def execute(self):
            assert self.filters=={'company_id':'c','version_id':version_id}
            return SimpleNamespace(data=[{'run_id':'run-old','snapshot':snapshot}] if owner['allowed'] else [])
        def rpc(self,name,payload):
            assert name=='restore_project_version';rpc.append(payload)
            return SimpleNamespace(execute=lambda:SimpleNamespace(data={'run_id':'run_revision_'+request,'estimate_id':'draft'}))
    monkeypatch.setattr(restore,'get_supabase_client',Client)
    monkeypatch.setattr(restore,'_copy_preview',lambda client,source,target:copies.append((source,target)))
    result=restore.restore_project_version(company_id='c',version_id=version_id,request_id=request)
    assert result['estimate_id']=='draft'
    assert copies==[('c/run-old/object-1/issued.webp','c/run_revision_'+request+'/object-1/issued.webp')]
    assert rpc[0]['p_previews']=={'object-1':'storage://rfq-estimation-evidence/c/run_revision_'+request+'/object-1/issued.webp'}
    owner['allowed']=False;copies.clear();rpc.clear()
    with pytest.raises(PermissionError):restore.restore_project_version(company_id='c',version_id=version_id,request_id=request)
    assert not copies and not rpc


def test_failed_preview_copy_never_creates_a_working_estimate(monkeypatch):
    from use_cases.project_version_restore import _copy_preview
    class BrokenStorage:
        def from_(self,_):return self
        def copy(self,*_):raise RuntimeError('Storage unavailable')
        def download(self,path):return path.encode()
    class Client:storage=BrokenStorage()
    with pytest.raises(RuntimeError,match='does not match'):_copy_preview(Client(),'source','different')


def test_restored_basis_preserves_costs_for_name_changes_but_not_cost_or_scope_changes():
    from use_cases.project_version_restore import restored_calculation_unchanged
    row={'object_id':'one','object_name':'Saved','quantity':1,'self_cost_ex_vat':100,'vat_amount':18,'self_cost_total':118,'approved':True,'status':'completed'}
    context={'estimate_id':'draft','object_basis':[row.copy()],'material_plan_updated_at':'2026-12-03T10:00:00Z'}
    def unchanged(rows,plan='2026-12-03T10:00:00+00:00',estimate='draft'):
        return restored_calculation_unchanged(context,estimate_id=estimate,objects=rows,plan_row={'updated_at':plan})
    assert unchanged([{**row,'object_name':'Renamed','updated_at':'2026-12-04T00:00:00Z'}])
    assert not unchanged([{**row,'self_cost_ex_vat':101}])
    assert not unchanged([row],plan='2026-12-03T10:00:01Z')
    assert not unchanged([row],estimate='new-full-estimate')
    assert not unchanged([])


def test_open_version_callback_prepares_saved_ignored_selection_and_clears_stale_widgets(monkeypatch):
    import streamlit as st
    from screens import projects,file_review
    from use_cases import project_version_restore
    st.session_state.clear();st.session_state.current_run_id='old'
    st.session_state['file_review_object_edits.one.name']='Stale browser text'
    monkeypatch.setattr(project_version_restore,'restore_project_version',lambda **_: {'run_id':'run_revision_test','estimate_id':'draft','ignored_object_ids':['two']})
    monkeypatch.setattr(file_review,'load_file_review_data',lambda _: {'run':{'file_name':'Drawing.pdf'},'objects':[{'object_id':'one','name':'Issued Name','quantity':3},{'object_id':'two','name':'Ignored','quantity':1}],'timings':{},'source':None})
    projects._open_project_version(company_id='c',version_id='v',request_id='a'*32)
    assert st.session_state.screen=='file_review' and st.session_state.current_estimate_id=='draft'
    assert st.session_state.file_review_object_edits['one']['name']=='Issued Name'
    assert st.session_state.file_review_object_edits['one']['quantity']==3
    assert st.session_state.file_review_object_edits['two']['ignored']
    assert st.session_state.file_review_saved_ignored_object_ids=={'two'}
    assert 'file_review_object_edits.one.name' not in st.session_state
    assert st.session_state.file_review_navigation_ready['data']['objects'][0]['name']=='Issued Name'


def test_saved_parts_report_is_hash_checked_then_bound_to_the_new_draft(monkeypatch):
    import json
    from types import SimpleNamespace
    from use_cases import project_version_restore as restore
    from use_cases import estimation_parts_check_runtime as parts
    context={'version_id':'issued','estimate_id':'draft','input_id_map':{'old-input':'new-input'},
             'parts_reference':{'run_id':'source-run','estimate_id':'source-estimate',
                                'details':{'report_sha256':'a'*64,'part_rows':2,'input_ids':['old-input']}}}
    report={'run_id':'source-run','estimate_id':'source-estimate','input_ids':['old-input'],'objects':{'one':{'parts':[]}}}
    reads=[];filters={}
    class Client:
        def table(self,name):assert name=='rfq_estimates';return self
        def select(self,_):return self
        def eq(self,k,v):filters[k]=v;return self
        def limit(self,_):return self
        def execute(self):return SimpleNamespace(data=[{'estimate_id':'source-estimate'}])
    monkeypatch.setattr(restore,'restored_calculation_context',lambda *a,**k:context)
    monkeypatch.setattr(parts,'_read_report_payload',lambda client,**k:reads.append(k) or json.dumps(report).encode())
    result=restore.restored_parts_check(client=Client(),company_id='c',run_id='run_revision_new',estimate_id='draft')
    payload=json.loads(result['payload'])
    assert filters=={'company_id':'c','run_id':'source-run','estimate_id':'source-estimate'}
    assert reads==[{'company_id':'c','run_id':'source-run','estimate_id':'source-estimate','digest':'a'*64}]
    assert payload['run_id']=='run_revision_new' and payload['estimate_id']=='draft'
    assert payload['input_ids']==['new-input'] and payload['objects']==report['objects']
    assert report['run_id']=='source-run'
    assert restore.restored_parts_check(client=Client(),company_id='c',run_id='run_revision_new',estimate_id='another-estimate') is None


def test_v512_renamed_identical_source_keeps_history_and_shows_each_uploaded_name():
    data=sample();before=deepcopy(data)
    data['versions'][0]['source_file_name']='Drawing_2.pdf'
    data['versions'][1]['source_file_name']='<new>.pdf'
    html=_projects_table(data)
    assert html.count('class="projects-file"') == 2
    assert 'Drawing_2.pdf</small>' in html and '&lt;new&gt;.pdf</small>' in html
    assert data['files'] == before['files']
    assert [v['version_number'] for v in data['versions']] == [1,2,3]
