import sys,os,json,time,ast
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
OUT=Path(__file__).parent
from src.services.map_resolver import resolve_address_update
from src.core.state import create_initial_state
from src.core.time_utils import now_iso
from src.config import settings
tree=ast.parse((OUT/'audit.py').read_text(encoding='utf8'))
addresses=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='addresses' for t in n.targets))
addresses.update({
 'gas_station':'cây xăng số 9 Kim Mã, Hà Nội','atm':'ATM Vietcombank, Hà Nội','supermarket':'GO! Thăng Long, Hà Nội','sport':'cổng 1 sân vận động Mỹ Đình',
 'embassy':'Đại sứ quán Nhật Bản, 27 Liễu Giai, Hà Nội','government':'Nhà Quốc hội, 1 Độc Lập, Hà Nội','park':'cổng phía Trần Nhân Tông công viên Thống Nhất, Hà Nội',
 'island':'đảo Cát Bà, Hải Phòng','border':'cửa khẩu Hữu Nghị, Lạng Sơn','port':'cảng Đình Vũ, Hải Phòng','ferry':'bến phà Vạn Phúc, Hà Nội',
 'village':'làng gốm Bát Tràng, Hà Nội','new_province':'thành phố Bắc Giang, tỉnh Bắc Ninh','old_province':'thành phố Bắc Giang, tỉnh Bắc Giang',
 'renamed_province':'thành phố Việt Trì, tỉnh Phú Thọ','ambiguous_city':'đường Nguyễn Huệ','duplicate_ward':'xã Tân Phú','block':'lô A3 khu đô thị Nam Trung Yên, Hà Nội',
 'building_floor':'tầng 30 tòa Lotte Center, 54 Liễu Giai, Hà Nội','basement':'hầm B2 tòa Keangnam, Hà Nội','unofficial':'ngõ ba gác sau chợ Nhà Xanh, Hà Nội',
 'km_marker':'Km 0 cao tốc Hà Nội Hải Phòng','dms':'21°01\'42.6\"N 105°51\'15.1\"E','gps_link':'https://maps.google.com/?q=21.0285,105.8542',
 'negative_house':'số -1 Cầu Giấy, Hà Nội','range_house':'số 12-14 Cầu Giấy, Hà Nội','missing_number':'số nhà chưa đánh số, thôn Trung, Đông Anh, Hà Nội',
 'historical_alias':'Big C Thăng Long, Hà Nội','regional_word':'hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội','airport_code':'HAN Terminal 2',
})
rows=[]
for name,address in addresses.items():
 for role in ['pickup','destination','stopovers:0']:
  slots=create_initial_state('matrix','0000011111','Matrix',now_iso(settings.SESSION_TIMEZONE),timezone=settings.SESSION_TIMEZONE)['booking_slots']
  tick=time.perf_counter()
  try:
   result=resolve_address_update({'value':address,'source_text':address,'metadata':{'operation':'replace'}},role,None,slots)
   rows.append({'case':name,'role':role,'input':address,'seconds':time.perf_counter()-tick,'result':result})
  except Exception as e:rows.append({'case':name,'role':role,'input':address,'exception':type(e).__name__})
 (OUT/'address-matrix.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
 print(name,flush=True)
print('matrix probes',len(rows))
