import os
from pathlib import Path
base=Path('.tmp/call-cause-analysis').resolve()
for k,v in {'LLM_MODE':'mock','MAP_MODE':'mock','RAG_ENABLED':'false','PERSISTENT_DB_PATH':str(base/'booking.sqlite3'),'ADMISSION_DB_PATH':str(base/'admission.sqlite3'),'APP_ENV':'local','CHROMA_DATA_DIR':str(base/'chroma')}.items():os.environ[k]=v
import asyncio,json
from types import SimpleNamespace
from unittest.mock import patch,AsyncMock,Mock
from src.config import settings
from src.core.state import create_initial_state
from src.services.nlu.extractor import run_llm_extractor
from src.services.fast_extract import simple_reply
from src.services.address_refinement import merge_address_detail
from src.services.service_area import explicit_province
from src.services.map_resolver import resolve_address_update
from src.services.qa_dispatcher import execute_route_qa_tool
from src.services.voice_controller import VoiceController
results=[]
def record(name,observed,check):
 assert check,(name,observed)
 results.append({'name':name,'observed':observed,'expected_observation':True})
def context(text):
 state=create_initial_state('synthetic','0','Synthetic','2026-10-15T20:00:00+07:00')
 return {'user_text':text,'booking_slots':state['booking_slots'],'last_bot_action':{'action_type':'confirm_slots','target_slots':['destination'],'metadata':{'type':'proposed_address'}}}
settings.LLM_MODE='groq'
with patch('src.services.nlu.extractor.validate_provider_configuration'),patch('src.services.nlu.extractor.extract_live',side_effect=AssertionError('unexpected model call')) as live:
 r=run_llm_extractor(context('Ừm đúng rồi.'))
 record('hesitant_approval_becomes_address_without_model',{'intents':r['intents'],'slots':[u['slot_name'] for u in r['extracted_slots']],'provider_calls':live.call_count},bool(r['extracted_slots']) and live.call_count==0)
 r=run_llm_extractor(context('Ừ đúng rồi.'))
 record('fixed_approval_now_confirms_without_model',{'intents':r['intents'],'slot_count':len(r['extracted_slots'])},'confirm' in r['intents'] and not r['extracted_slots'])
ctx=context('7');ctx['last_bot_action']={'action_type':'ask_slot','target_slots':['vehicle_type'],'metadata':{}}
record('bare_vehicle_digit_misses_fast_path',{'fast_path_result':simple_reply(ctx)},simple_reply(ctx) is None)
async def resume_probe(text):
 f=SimpleNamespace(resuming=False,closed=False,final_parts=[text],pending_action={},user_finished=0,user_speaking=False,partial='',segments=[],session=SimpleNamespace(clear_user_turn=Mock()),resume_offer={'synthetic':True},resume_choice_failed=AsyncMock(),choose_resume=AsyncMock())
 with patch('src.services.voice_controller.asyncio.sleep',new=AsyncMock()):await VoiceController._endpoint(f)
 return {'failed_choices':f.resume_choice_failed.await_count,'accepted_choices':f.choose_resume.await_count}
a=asyncio.run(resume_probe('Yêu cầu mới, đón tại địa điểm thử nghiệm'))
record('resume_with_details_rejected_before_nlu',a,a['failed_choices']==1)
a=asyncio.run(resume_probe('Yêu cầu mới'))
record('resume_exact_choice_accepted',a,a['accepted_choices']==1)
old='12 đường Thử Nghiệm, Hồ Chí Minh';merged=merge_address_detail(old,'Sân bay Nội Bài')
record('augment_keeps_old_outside_province',{'retained_outside_province':explicit_province(merged)=='Hồ Chí Minh'},explicit_province(merged)=='Hồ Chí Minh')
slots=create_initial_state('synthetic','0','Synthetic','2026-10-15T20:00:00+07:00')['booking_slots'];slots['destination'].update(raw=old,clarification_kind='out_of_area',status='needs_clarification')
with patch('src.services.map_resolver.vietmap_client.resolve_address',side_effect=AssertionError('unexpected map call')) as maps:
 r=resolve_address_update({'value':'Sân bay Nội Bài','metadata':{'operation':'augment'}},'destination',None,slots)
 record('outside_area_augment_rejected_without_model_or_map',{'clarification_kind':r['slot']['clarification_kind'],'map_calls':maps.call_count},r['slot']['clarification_kind']=='out_of_area' and maps.call_count==0)
record('natural_distance_wording_misses_route_tool',{'route_tool_matched':execute_route_qa_tool('Lộ trình khoảng bao nhiêu km nhỉ?',slots) is not None},execute_route_qa_tool('Lộ trình khoảng bao nhiêu km nhỉ?',slots) is None)
record('distance_synonym_reaches_tool',{'route_tool_matched':execute_route_qa_tool('Khoảng cách bao xa?',slots) is not None},execute_route_qa_tool('Khoảng cách bao xa?',slots) is not None)
with patch('src.services.map_resolver.geo_cache.lookup_address',return_value=[]), patch('src.services.map_resolver.vietmap_client.resolve_address',return_value={'tool_status':'NOT_FOUND'}) as maps:
 resolve_address_update({'value':'Địa điểm thử nghiệm','metadata':{'operation':'replace'}},'destination','Hà Nội',slots)
 record('session_city_not_forwarded_to_map_call',{'address_city_forwarded':maps.call_args.kwargs.get('address_city') is not None},'address_city' not in maps.call_args.kwargs)
from src.services.voice_controller import classify
act={'action_type':'confirm_slots','target_slots':['destination'],'metadata':{}}
a=classify('Đúng rồi',question_delivered=False,action=act);b=classify('Đúng rồi',question_delivered=True,action=act)
record('delivery_guard_changes_approval_before_model',{'before_delivery':a,'after_delivery':b},a=='backchannel' and b=='content')
Path('reports/call-causes-offline-20261015.json').write_text(json.dumps({'scope':'synthetic offline observations; not historical model evaluation','checks':results,'passed':len(results),'failed':0},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False,indent=2));print('PASS',len(results))
