import os,sys,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
OUT=Path(__file__).parent;os.environ['LLM_MODE']='mock';os.environ['PERSISTENT_DB_PATH']=str(OUT/'booking-probe-default.db')
from src.cli.runner import SessionRunner
rows=[]
for name,initial in [('valid','Đón tôi tại Làng Cổ Đường Lâm, Hà Nội đến Vincom Mega Mall Royal City bằng xe 4 chỗ, 2 người, đi ngay'),('fake','Đón tôi tại số 999999 đường Không Tồn Tại XYZ, Hà Nội đến Làng Cổ Đường Lâm, Hà Nội bằng xe 4 chỗ, 2 người, đi ngay')]:
 runner=SessionRunner('0000011122','Synthetic booking',db_path=str(OUT/f'booking-probe-{name}-{time.time_ns()}.db'))
 text=initial
 for i in range(16):
  tick=time.perf_counter();reply=runner.handle_turn(text);s=runner.graph.get_state({'configurable':{'thread_id':runner.session_id}}).values
  with runner.db.get_connection() as db:count=db.execute('select count(*) from bookings').fetchone()[0]
  rows.append({'case':name,'turn':i+1,'input':text,'reply':reply,'seconds':time.perf_counter()-tick,'slots':s['booking_slots'],'action':s['last_bot_action'],'status':s['booking_status'],'booking_count':count,'mode':'mock NLU / live Vietmap / actual CLI graph and isolated SQLite'})
  if s.get('is_terminal'):break
  action=s['last_bot_action'];kind=(action.get('metadata') or {}).get('type')
  if action['action_type']=='clarify_address' and kind=='ab':text='một'
  elif action['action_type'] in ['confirm_slots','confirm_booking'] or kind in ['proposed_address','confirm_area','confirm_composed']:text='đúng rồi'
  elif kind in ['pickup_detail','mega_poi_gate']:text='cổng chính'
  elif action['action_type']=='ask_slot':
   target=action['target_slots'][0]
   text={'vehicle_type':'xe 4 chỗ','pickup_time':'đi ngay','passengers':'2 người','pickup':'Đón tại Làng Cổ Đường Lâm, Hà Nội','destination':'đến Làng Cổ Đường Lâm, Hà Nội'}.get(target,'đúng rồi')
  else:break
(OUT/'booking-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps([{'case':x['case'],'turn':x['turn'],'input':x['input'],'reply':x['reply'],'status':x['status'],'bookings':x['booking_count']} for x in rows],ensure_ascii=False))
