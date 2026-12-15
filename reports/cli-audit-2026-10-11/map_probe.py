import sys,os,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from src.services.vietmap_client import vietmap_client
from src.services.driver_address import simplify_search_address
from src.services.service_area import search_area_params
queries=['12 Cầu Giấy, Hà Nội','15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội','15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội','12/3A Nguyễn Trãi, Hà Nội','cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội','sảnh A tầng 2 nhà ga T2 sân bay Nội Bài','Vincom Mega Mall Royal City','số 999999 đường Không Tồn Tại XYZ, Hà Nội']
rows=[]
for raw in queries:
 for query in dict.fromkeys([raw,simplify_search_address(raw)]):
  tick=time.perf_counter()
  try:
   response=vietmap_client._get_http_client().get('https://maps.vietmap.vn/api/autocomplete/v4',params={'apikey':vietmap_client.api_key,'text':query,**search_area_params()})
   body=response.json()
   rows.append({'raw':raw,'query':query,'seconds':time.perf_counter()-tick,'status':response.status_code,'data':body})
  except Exception as e:rows.append({'raw':raw,'query':query,'error':type(e).__name__})
Path(__file__).with_name('map-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print('map probes:',len(rows))
