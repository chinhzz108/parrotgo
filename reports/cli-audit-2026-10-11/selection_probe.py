import sys,os,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
OUT=Path(__file__).parent
from src.services.map_resolver import resolve_address_update
from src.core.state import create_initial_state
from src.core.time_utils import now_iso
from src.config import settings
matrix=json.loads((OUT/'address-matrix.json').read_text(encoding='utf8'));rows=[]
for row in matrix:
 if row['role']!='pickup' or row['case'] not in ['house','fake','foreign','typo','airport','mall','hospital','ward_only','crm']:continue
 slot=row['result']['slot'];slots=create_initial_state('selection','0000011111','Selection',now_iso(settings.SESSION_TIMEZONE),timezone=settings.SESSION_TIMEZONE)['booking_slots'];slots['pickup']=slot
 if not slot.get('candidates'):continue
 for index in range(min(2,len(slot['candidates']))):
  tick=time.perf_counter()
  result=resolve_address_update({'value':str(index+1),'metadata':{'operation':'augment','candidate_selection':index}},'pickup',None,slots)
  rows.append({'case':row['case'],'input':row['input'],'candidate':index+1,'result':result,'seconds':time.perf_counter()-tick})
for raw in ['Lăng Chủ tịch Hồ Chí Minh','Lăng Chủ tịch Hồ Chí Minh, Hà Nội','bệnh viện 108, Hà Nội','Bệnh viện Trung ương Quân đội 108, Hà Nội']:
 slots=create_initial_state('selection','0000011111','Selection',now_iso(settings.SESSION_TIMEZONE),timezone=settings.SESSION_TIMEZONE)['booking_slots']
 rows.append({'case':'name_comparison','input':raw,'result':resolve_address_update({'value':raw,'metadata':{}},'pickup',None,slots)})
(OUT/'selection-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print('selection probes',len(rows))
