"""Production auth/ready code, rotating one-use synthetic tokens, no external IO."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import base64,json,os,socket,time
import httpx
import streamlit as st
from supabase_auth import SyncGoTrueAdminAPI
from supabase_auth.errors import AuthApiError
from state import company_auth as auth, session_resume
from observability.runtime import new_runtime_trace, LABOR_BUILD_VERSION
import app as runtime_app
from app import _signal_ready
from styles.base import apply_base_css

_connect=socket.socket.connect
socket.socket.connect=lambda sock,address: _connect(sock,address) if not isinstance(address,tuple) or address[0] in {'127.0.0.1','::1','localhost'} else (_ for _ in ()).throw(AssertionError('nonlocal auth fixture IO'))
STATE=Path(os.environ['COSTERLY_UI_STATE_DIR']);STATE.mkdir(exist_ok=True,parents=True)
config_path=STATE/'auth-scenario.json';db_path=STATE/'auth-provider.json'
signup_path=STATE/'auth-signup.json'
SIGNUP_ATTEMPT='00000000-0000-0000-0000-000000000041'
SIGNUP_USER='00000000-0000-0000-0000-000000000042'
def settings():return json.loads(config_path.read_text()) if config_path.exists() else {}
def provider():return json.loads(db_path.read_text()) if db_path.exists() else {'generation':0,'refreshes':0}
def save(value):db_path.write_text(json.dumps(value))
def now():return time.time()+float(settings().get('offset',0))
class Clock:
 def time(self):return now()
 def __getattr__(self,name):return getattr(time,name)
auth.time=Clock()
session_resume.get_optional_secret=lambda name,default=None:{'COSTERLY_FAST_RESUME_ENABLED':'true','COSTERLY_SESSION_SEAL_KEY':base64.urlsafe_b64encode(b'0'*32).decode()}.get(name,default)
def mint(n):return SimpleNamespace(access_token=f'synthetic-access-{n}',refresh_token=f'synthetic-refresh-{n}',expires_at=int(now())+3600)
class Provider:
 def verify_otp(self, payload):
  signup=json.loads(signup_path.read_text())
  assert payload['email']==signup['login_email'] and payload['type']=='email'
  if payload['token']!=signup['code']:
   raise AuthApiError('Synthetic expired code',403,'otp_expired')
  signup['confirmed']=True
  signup_path.write_text(json.dumps(signup))
  data=provider();data['generation']+=1;save(data)
  return SimpleNamespace(user=SimpleNamespace(id=SIGNUP_USER),session=mint(data['generation']))

 def sign_in_with_password(self,credentials):
  data=provider();data['generation']+=1;data['signins']=data.get('signins',0)+1;save(data)
  config=settings()
  if config.get('build_after_signin'):
   config['build']=config['build_after_signin'];config_path.write_text(json.dumps(config))
  session=mint(data['generation'])
  if config.get('member_logout'):
   actor=str(st.query_params.get('actor') or 'owner')
   session.access_token='fixture-actor:'+actor
  return SimpleNamespace(session=session)
 def refresh_session(self,token):
  data=provider()
  if settings().get('revoked') or token!=f"synthetic-refresh-{data['generation']}":
   raise AuthApiError('Synthetic expired/reused token',400,'refresh_token_already_used')
  data['generation']+=1;data['refreshes']+=1;save(data)
  return SimpleNamespace(session=mint(data['generation']))
auth._auth_client=lambda:SimpleNamespace(auth=Provider())
def access(token,**_):
 if settings().get('signup_code_flow') and signup_path.exists():
  signup=json.loads(signup_path.read_text())
  return auth.CompanyAccess(SIGNUP_USER,signup['email'],'fixture-company' if signup.get('company_created') else None,'owner',token)
 if settings().get('member_logout'):
  actor=token.removeprefix('fixture-actor:')
  company=None if actor=='member' and settings().get('member_removed') else 'fixture-company'
  return auth.CompanyAccess('fixture-'+actor,'fixture@example.invalid',company,'owner' if actor=='owner' else 'member',token)
 return auth.CompanyAccess('fixture-user','fixture@example.invalid','fixture-company','owner',token)
auth._company_access_via_rls=access
class MemberClient:
 def rpc(self,name,params):
  assert name=='remove_company_member_access'
  assert params=={'p_company_id':'fixture-company','p_owner_id':'fixture-owner','p_member_id':'fixture-member'}
  return self
 def execute(self):
  config=settings();config['member_removed']=True;config_path.write_text(json.dumps(config))
  return SimpleNamespace(data='fixture-member')
if settings().get('member_logout'):auth._server_client=lambda:MemberClient()

def configure_signup_code_flow():
 invitation=auth.InvitationContext('create','A'*43)

 def auth_response(request):
  signup=json.loads(signup_path.read_text()) if signup_path.exists() else {}
  path=request.url.path
  link={}
  if path=='/admin/generate_link' and request.method=='POST':
   payload=json.loads(request.content)
   assert payload['type']=='signup' and payload['email'].endswith('@accounts.costerly.ai')
   if payload.get('password'):
    signup={'login_email':payload['email'],'app_metadata':{},'issued_code':'01234567'}
   else:
    assert payload['email']==signup['login_email']
    signup['issued_code']='06543210'
   link={
    'email_otp':signup['issued_code'],'action_link':'https://auth.fixture.invalid/verify',
    'hashed_token':'fixture-hash','redirect_to':'https://auth.fixture.invalid/','verification_type':'signup',
   }
  else:
   assert path==f'/admin/users/{SIGNUP_USER}' and request.method in {'PUT','GET'}
   if request.method=='PUT':
    signup['app_metadata']=json.loads(request.content)['app_metadata']
  signup_path.write_text(json.dumps(signup))
  return httpx.Response(200,json={
   'id':SIGNUP_USER,'aud':'authenticated','email':signup['login_email'],
   'created_at':'2026-12-11T00:00:00Z','app_metadata':signup['app_metadata'],'user_metadata':{},**link,
  })

 def signup_rpc(name, payload):
  if name=='company_auth_accounts_for_email':
   assert payload=={'p_email':'owner@example.invalid'}
   value=[{'company_id':'041'}]
  else:
   assert name=='reserve_company_auth_mail'
   assert payload=={'p_kind':'company_signup','p_scope_hash':auth.invite_token_hash(invitation.token)}
   value=True
  return SimpleNamespace(execute=lambda:SimpleNamespace(data=value))

 def save_scoped_account(row, *, returning):
  assert returning=='minimal' and row=={'user_id':SIGNUP_USER,'contact_email':'owner@example.invalid'}
  signup=json.loads(signup_path.read_text())
  signup['scope_saved']=True
  signup_path.write_text(json.dumps(signup))
  return SimpleNamespace(execute=lambda:None)

 def signup_table(name):
  assert name=='company_scoped_accounts'
  return SimpleNamespace(insert=save_scoped_account)

 def record_signup(_client, **values):
  assert values['user_id']==SIGNUP_USER and values['invitation_token']==invitation.token
  signup=json.loads(signup_path.read_text())
  assert signup['login_email']==values['email'] and signup['scope_saved']
  signup.update(name=values['organization_name'],verified=False)
  signup_path.write_text(json.dumps(signup))
  return SIGNUP_ATTEMPT

 def send_code(email, name, code):
  signup=json.loads(signup_path.read_text())
  signup.update(email=email,code=code)
  assert signup['name']==name and signup['issued_code']==code
  signup_path.write_text(json.dumps(signup))

 def pending_signup(_client, attempt, token_hash):
  if attempt!=SIGNUP_ATTEMPT or token_hash!=auth.invite_token_hash(invitation.token) or not signup_path.exists():
   return None
  signup=json.loads(signup_path.read_text())
  return {'user_id':SIGNUP_USER,'email':signup['login_email'],'represented_organization_name':signup['name']}

 auth.require_public_invitation_request=lambda:None
 auth.invitation_from_url=lambda:invitation
 auth.legal_consent_enabled=lambda:True
 auth.company_mail_configured=lambda:not settings().get('mail_unavailable')
 def documents(_client):
  if settings().get('documents_unavailable'):
   raise RuntimeError('No published registration documents')
  return object()
 auth.current_legal_documents=documents
 admin=SyncGoTrueAdminAPI(url='https://auth.fixture.invalid',http_client=httpx.Client(transport=httpx.MockTransport(auth_response)))
 auth._server_client=lambda:SimpleNamespace(auth=SimpleNamespace(admin=admin),rpc=signup_rpc,table=signup_table)
 auth.record_pending_registration=record_signup
 auth.pending_registration_for_invitation=pending_signup
 auth.send_company_confirmation=send_code
 return invitation

st.set_page_config(page_title='Auth resume fixture',layout='wide')
if st.query_params.get('auth_controls_fixture') == '1':
 apply_base_css()
 with patch.object(auth, 'current_legal_documents', return_value=object()), patch.object(auth, '_server_client', return_value=object()):
  auth.render_login_or_signup(auth.InvitationContext('create', 'A' * 43))
 st.stop()
st.session_state._runtime_run_sequence=int(st.session_state.get('_runtime_run_sequence',0))+1
trace=new_runtime_trace(started_at=time.perf_counter(),session_state=st.session_state,requested_trace_id=st.query_params.get('obs_trace'),screen='upload',build_version=settings().get('build',LABOR_BUILD_VERSION))
if not auth.sync_browser_auth_session(trace_id=trace.trace_id,run_id=trace.run_id,run_sequence=st.session_state._runtime_run_sequence):st.stop()
current=auth.current_company_access(trace=trace)
if settings().get('signup_code_flow'):
 invitation=configure_signup_code_flow()
 apply_base_css()
 if current is None:
  if st.query_params.get('invite') != invitation.token:
   invitation=None
  if not runtime_app._show_invalid_invitation(trace,invitation):
   auth.render_login_or_signup(invitation)
   _signal_ready(trace,'login')
 else:
  if current.company_id is None:
   def complete(_client, user_id):
    assert user_id==SIGNUP_USER
    time.sleep(0.6)
    signup=json.loads(signup_path.read_text())
    assert signup['confirmed']
    signup['company_created']=True
    signup['completion_calls']=signup.get('completion_calls',0)+1
    signup_path.write_text(json.dumps(signup))
    return 'fixture-company'
   with patch.object(runtime_app,'get_supabase_client',return_value=object()), \
        patch.object(runtime_app,'pending_registration_for_user',return_value=object()), \
        patch.object(runtime_app,'complete_pending_registration',side_effect=complete):
    if runtime_app._complete_verified_registration(current.user_id):
     st.rerun()
  st.markdown('<h1 class="company-profile-heading">Company Profile</h1>',unsafe_allow_html=True)
  with st.container(key='costerly_header_controls'):st.button('Profile')
  st.tabs(['Company'])
  _signal_ready(trace,'account',company_id=current.company_id)
 st.stop()
if current is None or (settings().get('member_logout') and current.company_id is None):
 st.markdown('<div class="auth-brand">Sign in</div>',unsafe_allow_html=True)
 def signin():
  auth.sign_in('fixture@example.invalid','synthetic-password')
 with st.form('signin'):
  st.form_submit_button('Fixture sign in',on_click=signin)
 _signal_ready(trace,'login')
else:
 st.session_state.auth_user_id=current.user_id
 st.session_state.auth_company_id=current.company_id
 with st.container(key='costerly_header_controls'):st.button('Fixture rerun')
 st.markdown('<div class="upload-screen__hero">Authenticated Upload</div>',unsafe_allow_html=True)
 st.file_uploader('File',key='fixture_upload')
 st.markdown('<div data-auth-user="'+current.user_id+'">Signed in</div>',unsafe_allow_html=True)
 if settings().get('member_logout') and current.user_id=='fixture-owner':
  st.button('Fixture remove member',on_click=auth.remove_company_member,args=(current,'fixture-member'))
 st.caption('restore: '+str(st.session_state.get('_browser_auth_sync_outcome')))
 _signal_ready(trace,'upload',company_id='fixture-company')
