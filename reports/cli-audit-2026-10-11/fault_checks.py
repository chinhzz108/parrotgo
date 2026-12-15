import sys,os,json,time,sqlite3,copy
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
OUT=Path(__file__).parent
os.environ['PERSISTENT_DB_PATH']=str(OUT/'fault-default.db')
from src.config import settings
settings.LLM_MODE='mock';settings.MAP_MODE='mock';settings.RAG_ENABLED=False
from src.cli.runner import SessionRunner
from src.core.state import create_initial_state,empty_address_slot
from src.core.time_utils import now_iso
from src.core.nodes.persistence import persistence_node
from src.core.validators import check_is_ready_to_book
from src.services.llm_extractor import ExtractorServiceError
from src.services.service_area import in_service_area
checks=[]
def check(name,passed,**evidence):checks.append(dict(name=name,passed=bool(passed),**evidence))
run_id=str(time.time_ns())
def runner(n):return SessionRunner('0000011111','Fault audit',db_path=str(OUT/(n+'-'+run_id+'.db')))
def state(r):return r.graph.get_state({'configurable':{'thread_id':r.session_id}}).values
for code in ['provider_error','invalid_json','invalid_response','empty_response']:
 r=runner(code)
 with patch('src.core.nodes.extractor.run_llm_extractor',side_effect=ExtractorServiceError('groq',code)):
  reply=r.handle_turn('Đón tôi tại Ga Hà Nội');s=state(r)
  check('nlu_'+code,s['nlu_error']['code']==code and not s['ready_to_book'] and not s['is_terminal'],reply=reply)
r=runner('map_error')
with patch('src.services.map_resolver.vietmap_client.resolve_address',return_value={'tool_status':'API_ERROR'}):
 for i in range(2):
  reply=r.handle_turn('Đón tôi ở Ga Hà Nội');s=state(r)
  check('map_failure_'+str(i+1),not s['ready_to_book'] and s['booking_status']!='booked',reply=reply,status=s['booking_status'])
r=runner('persist_error')
with patch.object(r.db,'persist_turn',side_effect=sqlite3.OperationalError('synthetic database locked')):
 reply=r.handle_turn('Đón tôi ở Ga Hà Nội');s=state(r)
 check('ordinary_commit_failure',s.get('persistence_error')=='commit_failed' and not s['is_terminal'],reply=reply)

class FailedDB:
 def persist_turn(self,s):raise sqlite3.OperationalError('synthetic disk full')
for status in ['booking_pending','canceled','operator_required']:
 s=create_initial_state('fault','0000011111','Fault',now_iso(settings.SESSION_TIMEZONE),timezone=settings.SESSION_TIMEZONE)
 s.update(booking_status=status,is_terminal=True)
 res=persistence_node(s,FailedDB())
 check('commit_failure_'+status,not res['is_terminal'] and res['booking_status']!='booked',result=res)

base=create_initial_state('ready','0000011111','Ready',now_iso(settings.SESSION_TIMEZONE),timezone=settings.SESSION_TIMEZONE)
for name in ['pickup','destination']:
 slot=empty_address_slot();slot.update(address_name='Ga Hà Nội',formatted='Ga Hà Nội, Phường Văn Miếu, Hà Nội',components={'ward':'Phường Văn Miếu','province_city':'Hà Nội'},coords={'lat':21.025,'lng':105.841},location_precision='anchor',status='confirmed',service_area_allowed=True)
 base['booking_slots'][name]=slot
base['booking_slots']['vehicle_type']={'value':'oto_4_cho','status':'confirmed'}
base['booking_slots']['pickup_time'].update(value='now',status='confirmed')
check('ready_valid',check_is_ready_to_book(base['booking_slots'],base['turn_received_at']))
for field,value in [('coords',None),('service_area_allowed',False),('requires_confirmation',True),('needs_pickup_detail',True),('status','needs_clarification'),('formatted',None),('components',{})]:
 s=copy.deepcopy(base['booking_slots']);s['pickup'][field]=value
 check('ready_reject_'+field,not check_is_ready_to_book(s,base['turn_received_at']))
for coords,province,allowed in [({'lat':21.03722,'lng':105.8375},'Hà Nội',True),({'lat':10.8,'lng':106.7},'Hồ Chí Minh',False),({'lat':22.3,'lng':105.8},'Hà Nội',False),({'lat':91,'lng':105},'Hà Nội',False),(None,'Hà Nội',False)]:
 check('service_area_'+str(coords),in_service_area(coords,province)==allowed)

# End-to-end persistence with verified synthetic addresses, actual graph and SQLite.
r=runner('book_recovery');r.start_new_session()
seed=copy.deepcopy(base);seed.update(session_id=r.session_id,customer_phone=r.phone,customer_name=r.name,booking_status='confirming',ready_to_book=True,booking_revision=1,last_bot_action={'action_type':'confirm_booking','target_slots':['pickup','destination','vehicle_type','pickup_time'],'metadata':{'booking_revision':1}})
r.graph.update_state({'configurable':{'thread_id':r.session_id}},seed);r.is_first_turn=False
with patch.object(r.db,'persist_turn',side_effect=sqlite3.OperationalError('synthetic locked')):
 reply=r.handle_turn('đúng rồi');s=state(r)
 check('booking_failed_commit_no_success',s['booking_status']=='confirming' and not s['is_terminal'],reply=reply)
reply=r.handle_turn('đúng rồi');s=state(r)
with r.db.get_connection() as db:count=db.execute('select count(*) from bookings').fetchone()[0]
check('booking_commit_retry',s['booking_status']=='booked' and s['is_terminal'] and count==1,reply=reply,booking_count=count)
try:r.handle_turn('đúng rồi');terminal_rejected=False
except ValueError:terminal_rejected=True
with r.db.get_connection() as db:count=db.execute('select count(*) from bookings').fetchone()[0]
check('duplicate_confirmation_one_booking',count==1 and terminal_rejected,booking_count=count,terminal_call_rejected=terminal_rejected)
(OUT/'fault-results.json').write_text(json.dumps({'mode':'synthetic fault injection / offline, not live accuracy','checks':checks},ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'checks':len(checks),'failed':[x['name'] for x in checks if not x['passed']]},ensure_ascii=False))
