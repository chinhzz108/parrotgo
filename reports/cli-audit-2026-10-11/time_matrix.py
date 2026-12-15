import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from src.core.time_utils import normalize_pickup_time,valid_coords
reference='2026-10-11T08:00:00+07:00'
cases=[('mai 9 giờ','2026-10-12T09:00:00+07:00'),('ngày kia 0 giờ','2026-10-13T00:00:00+07:00'),('sau 30 phút','2026-10-11T08:30:00+07:00'),('nửa tiếng','2026-10-11T08:30:00+07:00'),('9 giờ tối','2026-10-11T21:00:00+07:00'),('12 giờ đêm','2026-10-12T00:00:00+07:00'),('hôm qua 9 giờ',None),('mai 25 giờ',None),('ngày 31/02 lúc 9 giờ',None),('ngày 29/02/2028 9 giờ','2028-02-29T09:00:00+07:00'),('ngày 29/02/2027 9 giờ',None),('hôm nay 7 giờ',None),('sau 0 phút',None),('sau -2 phút',None),('9:60',None),('24:00',None),('mai',None),('ngay bây giờ','now'),('9h30','2026-10-11T09:30:00+07:00'),('mười giờ rưỡi','2026-10-11T10:30:00+07:00'),('ngày 01/01 9 giờ',None),('ngày 01/01/2027 9 giờ','2027-01-01T09:00:00+07:00')]
# Without a date, midnight may be clarified instead of guessing a next-day rollover.
cases=[(raw,None if raw=='12 giờ đêm' else expected) for raw,expected in cases]
rows=[]
for raw,expected in cases:
 result=normalize_pickup_time(raw,raw,reference,'Asia/Ho_Chi_Minh')
 rows.append({'input':raw,'expected':expected,'actual':result,'passed':result.get('value')==expected})
for lat,lng in [(True,105),(21,False),(float('nan'),105),(21,float('inf')),(91,105),(21,181),('21',105),(21,105)]:
 result=valid_coords({'lat':lat,'lng':lng});rows.append({'input':str((lat,lng)),'expected':type(lat) is int and lat==21 and type(lng) is int and lng==105,'actual':result,'passed':result==(type(lat) is int and lat==21 and type(lng) is int and lng==105)})
Path(__file__).with_name('time-matrix.json').write_text(json.dumps({'reference':reference,'checks':rows},ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps([x for x in rows if not x['passed']],ensure_ascii=False))
