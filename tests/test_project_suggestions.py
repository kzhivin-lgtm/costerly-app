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


def test_suggestion_catalog_pages_are_company_scoped_and_partner_only():
    from types import SimpleNamespace
    from use_cases.project_suggestions import load_project_suggestions
    reads=[]
    class Query:
        def __init__(self,table):self.table=table;self.filters={};self.offset=0
        def select(self,*args):return self
        def eq(self,key,value):self.filters[key]=value;return self
        def order(self,*args):return self
        def range(self,start,end):self.offset=start;return self
        def execute(self):
            expected={'company_id':'company'}
            if self.table=='organizations':expected['is_partner']=True
            assert self.filters==expected
            reads.append((self.table,self.offset))
            count=1000 if self.offset==0 else 1
            key='organization_id' if self.table=='organizations' else 'project_id'
            return SimpleNamespace(data=[{key:str(self.offset+i),'name':f'Name {self.offset+i}'} for i in range(count)])
    class Client:
        def table(self,name):return Query(name)
    result=load_project_suggestions(Client(),'company')
    assert result['company_id']=='company'
    assert len(result['organizations'])==len(result['projects'])==1001
    assert reads==[('organizations',0),('organizations',1000),('projects',0),('projects',1000)]
