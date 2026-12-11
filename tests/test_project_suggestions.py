from use_cases.project_suggestions import canonical_key, matching_project, selected_project_id


def catalog():
    return {"company_id":"company", "organizations":[{"organization_id":"partner-a","name":"Studio A"},
            {"organization_id":"partner-b","name":"Studio B"}],
            "projects":[{"project_id":"a","name":"Tverskaya","partner_organization_id":"partner-a"},
                        {"project_id":"b","name":"Tverskaya","partner_organization_id":"partner-b"},
                        {"project_id":"none","name":"No Partner","partner_organization_id":None}]}


def test_same_project_name_keeps_the_selected_parent_and_stable_id():
    assert matching_project(catalog(),partner="Studio A",project="Tverskaya")["project_id"] == "a"
    assert matching_project(catalog(),partner="Studio B",project="Tverskaya")["project_id"] == "b"
    assert matching_project(catalog(),partner="Unknown",project="No Partner")["project_id"] == "none"
    assert matching_project(catalog(),partner="New Studio",project="Tverskaya") is None
    assert matching_project(catalog(),partner="Studio A",project="Tverskay") is None


def test_manual_edits_or_company_change_clear_a_stale_selected_id():
    selected={"company_id":"company","project_id":"a","project_name":"Tverskaya","partner":"Studio A"}
    assert selected_project_id(selected,company_id="company",project_name="Tverskaya",partner="Studio A") == "a"
    for company,project,partner in (("other","Tverskaya","Studio A"),("company","New name","Studio A"),("company","Tverskaya","Studio B")):
        assert selected_project_id(selected,company_id=company,project_name=project,partner=partner) is None
    assert canonical_key(" Unknown ") == ""


def test_suggestion_catalog_pages_are_company_scoped_and_only_partners_are_suggested():
    from types import SimpleNamespace
    from use_cases.project_suggestions import load_project_suggestions
    reads=[]
    class Query:
        def __init__(self,table):self.table=table;self.filters={};self.offset=0
        def select(self,*args):return self
        def eq(self,key,value):self.filters[key]=value;return self
        def or_(self,expression):self.filters["or"]=expression;return self
        def order(self,*args):return self
        def range(self,start,end):self.offset=start;return self
        def execute(self):
            expected={'company_id':'company'}
            if self.table=='organizations':expected['or']='is_partner.eq.true,is_client.eq.true'
            assert self.filters==expected
            reads.append((self.table,self.offset))
            count=1000 if self.offset==0 else 1
            key='organization_id' if self.table=='organizations' else 'project_id'
            return SimpleNamespace(data=[{key:str(self.offset+i),'name':f'Name {self.offset+i}', 'is_partner':i!=0, 'is_client':i==0} for i in range(count)])
    class Client:
        def table(self,name):return Query(name)
    result=load_project_suggestions(Client(),'company')
    assert result['company_id']=='company'
    assert len(result['organizations'])==999 and len(result['clients'])==2
    assert len(result['projects'])==1001
    assert reads==[('organizations',0),('organizations',1000),('project_history_projects',0),('project_history_projects',1000)]


def test_pending_project_caption_uses_company_markup_before_estimation_completes(monkeypatch):
    import pandas as pd
    import streamlit as st
    from screens import file_review
    st.session_state.clear()
    calls = []
    monkeypatch.setattr(file_review,'get_supabase_client',lambda:object())
    def settings(client, company):
        calls.append(company)
        return pd.DataFrame([{'sale_price_markup_percent':80}])
    monkeypatch.setattr('db.repositories.fetch_company_overhead_settings',settings)
    file_review._prepare_objects_estimation_seed(objects=[{'object_id':'one','name':'Cabinet','quantity':1}],
        object_edits={},ignored_object_ids=set(),company_id='company')
    assert calls == ['company']
    assert st.session_state.objects_estimation_seed_rows[0]['suggestion'] == 'suggested: SC + 80%'
    assert st.session_state.objects_estimation_seed_rows[0]['status'] == 'pending'


def test_project_features_follow_visible_panels_lighting_and_owned_solid_wood():
    from use_cases.estimation import _object_visible_materials
    plan = {'lines':[
        {'selection_key':'mdf_hdf|board_type=mdf|thickness=17','allocations':[
            {'object_id':'one','part_id':'physical:door_front:0','area_mm2':1000000}]},
        {'selection_key':'timber_solid_wood_panel|thickness=40','allocations':[
            {'object_id':'one','part_id':'physical:worktop:0'}]},
        {'selection_key':'assumption:shelf:timber_solid_wood_panel:sheet','label_specifications':{'thickness_mm':30},'allocations':[
            {'object_id':'one','part_id':'physical:loose_shelf:0'}]},
        {'selection_key':'hardware_electrical_component','display_name':'LED strip','allocations':[{'object_id':'one','part_id':'opaque-led'}]},
        {'selection_key':'timber_solid_wood_panel|thickness=60','allocations':[{'object_id':'other','part_id':'physical:worktop:1'}]},
    ]}
    caption = _object_visible_materials(plan,{},'one')
    assert 'Visible panels' in caption and '40 mm solid wood worktop' in caption and 'LED' in caption
    assert '30 mm solid wood shelf' in caption
    assert '60 mm' not in caption
    assert _object_visible_materials({'lines':[]},{},'one') == ''


def test_project_front_material_survives_manual_area_and_follows_selected_offer():
    from use_cases.estimation import _object_visible_materials
    plan = {'front_panel_groups': {'one': [{'id': 'front', 'part_ids': ['B01:door_front:001']}]},
            'lines': [{'selection_key': 'mdf_hdf|surface=acrylic_one_sided|thickness=17',
                       'display_name': 'MDF 17 mm acrylic one-sided',
                       'allocations': [{'object_id': 'one', 'material_requirement_id': 'front',
                                        'demand_id': 'one:front:manual-norm', 'area_mm2': 40000000}]}]}
    assert _object_visible_materials(plan, {}, 'one') == 'Visible panels: MDF 17 mm acrylic one-sided'
    assert _object_visible_materials(plan, {}, 'other') == ''
    plan['lines'][0].update(selection_key='plywood|thickness=17', display_name='Laminated plywood 17 mm two-sided')
    assert _object_visible_materials(plan, {}, 'one') == 'Visible panels: Laminated plywood 17 mm two-sided'
