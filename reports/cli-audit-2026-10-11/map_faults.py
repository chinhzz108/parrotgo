import sys,json,httpx
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from src.services.vietmap_v4 import resolve
row={'ref_id':'synthetic','name':'Ga Hà Nội','display':'Ga Hà Nội, Phường Văn Miếu, Hà Nội','ward':'Phường Văn Miếu','city':'Hà Nội'}
detail={**row,'lat':21.025,'lng':105.841}
fixtures=[('http_500',500,{},200,detail,'API_ERROR'),('http_429',429,{},200,detail,'API_ERROR'),('empty',200,[],200,detail,'NOT_FOUND'),('bad_body',200,'bad',200,detail,'NOT_FOUND'),('missing_ref',200,[{'name':'Ga Hà Nội'}],200,detail,'NOT_FOUND'),('place_500',200,[row],500,{},'API_ERROR'),('missing_coords',200,[row],200,row,'AMBIGUOUS'),('invalid_coords',200,[row],200,{**detail,'lat':91},'AMBIGUOUS'),('outside',200,[row],200,{**detail,'lat':22.5},'NOT_FOUND'),('valid',200,[row],200,detail,'SUCCESS'),('duplicate',200,[row,row],200,detail,'SUCCESS'),('place_array',200,[row],200,[],'API_ERROR')]
checks=[]
for name,status,body,pstatus,pbody,expected in fixtures:
 def handler(request):
  return httpx.Response(pstatus if '/place/' in request.url.path else status,json=pbody if '/place/' in request.url.path else body)
 with httpx.Client(transport=httpx.MockTransport(handler)) as http:
  client=SimpleNamespace(api_key='synthetic',_get_http_client=lambda:http)
  try:result=resolve(client,'Ga Hà Nội',{});checks.append({'name':name,'expected':expected,'result':result,'passed':result['tool_status']==expected})
  except Exception as e:checks.append({'name':name,'exception':type(e).__name__,'passed':False})
for name in ['timeout','connect_error','invalid_json']:
 def handler(request):
  if name=='timeout':raise httpx.ReadTimeout('synthetic')
  if name=='connect_error':raise httpx.ConnectError('synthetic')
  return httpx.Response(200,content=b'not json')
 with httpx.Client(transport=httpx.MockTransport(handler)) as http:
  result=resolve(SimpleNamespace(api_key='synthetic',_get_http_client=lambda:http),'Ga Hà Nội',{})
  checks.append({'name':name,'result':result,'passed':result['tool_status']=='API_ERROR'})
Path(__file__).with_name('map-faults.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
print('checks',len(checks),'failed',[x['name'] for x in checks if not x['passed']])
