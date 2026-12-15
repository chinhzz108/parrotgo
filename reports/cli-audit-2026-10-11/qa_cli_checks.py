import os,sys,json,time,copy,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
OUT=Path(__file__).parent
from src.core.state import create_initial_state,empty_address_slot
from src.services.qa_dispatcher import execute_route_qa_tool,inspect_session_state
from src.config import settings
slots=create_initial_state('qa','0000011111','QA','2026-10-11T08:00:00+07:00',timezone=settings.SESSION_TIMEZONE)['booking_slots']
checks=[]
for query in ['Đi bao xa và bao lâu?','Tài xế bao lâu đến?','Thời tiết có mưa không?']:
 result=execute_route_qa_tool(query,slots);checks.append({'name':'missing_context: '+query,'passed':bool(result) and not result['success'],'result':result})
for name,coords in [('pickup',{'lat':21.025,'lng':105.841}),('destination',{'lat':21.027,'lng':105.852})]:
 slots[name].update(coords=coords,status='confirmed',requires_confirmation=False,formatted='Synthetic '+name)
before=copy.deepcopy(slots)
result=execute_route_qa_tool('Đi bao xa và bao lâu?',slots)
checks.append({'name':'confirmed_route_estimate','passed':bool(result) and result['success'] and slots==before,'result':result})
via=copy.deepcopy(slots);address=empty_address_slot();address.update(coords={'lat':21.25,'lng':105.75},status='confirmed',requires_confirmation=False,formatted='Synthetic long detour')
via['stopovers']=[{'order':1,'address':address}]
detour=execute_route_qa_tool('Đi bao xa và bao lâu?',via)
checks.append({'name':'route_accounts_for_stopovers','passed':detour['metadata']!=result['metadata'],'direct':result,'detour':detour})
for q in ['Nãy tôi đặt đi đâu?','Điểm đón ở đâu?','Tôi đi xe gì?']:
 before=copy.deepcopy(slots);result=inspect_session_state(q,slots)
 checks.append({'name':'state: '+q,'passed':slots==before and bool(result),'result':result})
env=dict(os.environ);env.update(LLM_MODE='mock',PERSISTENT_DB_PATH=str(OUT/'idle-cli.db'),PYTHONDONTWRITEBYTECODE='1')
p=subprocess.Popen([sys.executable,'-m','src.cli.runner','--non-interactive','--phone','0000009898','--name','Idle CLI check'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8',env=env)
p.stdin.write('chào\n');p.stdin.flush();first=p.stdout.readline()
tick=time.perf_counter();time.sleep(11);alive=p.poll() is None
p.stdin.close();p.stdin=None
stdout,stderr=p.communicate(timeout=10)
checks.append({'name':'cli_idle_observation','passed':p.returncode==0,'first_reply':first,'still_waiting_after_11_seconds':alive,'additional_stdout_after_EOF':stdout,'seconds':time.perf_counter()-tick,'configured_answer_wait':settings.ANSWER_WAIT_SECONDS,'note':'CLI keeps blocking on input; no automatic timeout message observed. Whether a product defect depends on whether timeout is required for text CLI.'})
(OUT/'qa-cli-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'checks':len(checks),'failed':[x['name'] for x in checks if not x['passed']]},ensure_ascii=False))
