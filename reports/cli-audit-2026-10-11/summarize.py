import json,csv,statistics,math,collections
from pathlib import Path
OUT=Path(__file__).parent
r=json.loads((OUT/'results.json').read_text(encoding='utf8'))
def stats(values):
 values=sorted(values)
 if not values:return {'n':0}
 def percentile(p):
  x=(len(values)-1)*p;i=int(x);return values[i]+(values[min(i+1,len(values)-1)]-values[i])*(x-i)
 return {'n':len(values),'mean':statistics.mean(values),'p50':percentile(.5),'p90':percentile(.9),'p95':percentile(.95),'max':max(values),'min':min(values)}
success=[t for t in r['turns'] if not t.get('nlu_error') and not t.get('exception')]
bench={
 'all_processing':stats([t.get('processing_seconds',t['seconds']) for t in r['turns']]),
 'no_nlu_error_processing':stats([t.get('processing_seconds',t['seconds']) for t in success]),
 'groq_http_200':stats([x['seconds'] for x in r['requests'] if x['host']=='api.groq.com' and x.get('status')==200]),
 'map_http_200':stats([x['seconds'] for x in r['requests'] if x['host']=='maps.vietmap.vn' and x.get('status')==200]),
 'groq_server':stats([x['usage']['total_time'] for x in r['requests'] if x.get('usage') and 'total_time' in x['usage']]),
}
for node in ['extractor_node','map_service_node','qa_dispatcher_node','persistence_node']:
 bench[node]=stats([max(0,t['nodes'][node]-(t.get('throttle_seconds',0) if node=='extractor_node' else 0)) for t in success if node in t['nodes']])
groq=[x for x in r['requests'] if x['host']=='api.groq.com']
max_window=max((sum(0<=y['start_monotonic']-x['start_monotonic']<60 for y in groq) for x in groq),default=0)
bench['max_groq_requests_in_60s']=max_window
bench['groq_status_counts']=dict(collections.Counter(str(x.get('status',x.get('exception'))) for x in groq))
bench['turn_count']=len(r['turns']);bench['case_count']=len(set(t['case'] for t in r['turns']))
bench['nlu_error_count']=sum(bool(t.get('nlu_error')) for t in r['turns'])
bench['source_unchanged']=r.get('source_unchanged')
bench['elapsed_seconds']=r.get('elapsed_seconds')
(OUT/'benchmark.json').write_text(json.dumps(bench,ensure_ascii=False,indent=2),encoding='utf8')
lines=['# Nhật ký kiểm thử CLI live','', 'Thời gian xử lý đã trừ thời gian chờ chủ động giữa request. “Không lỗi NLU” không có nghĩa địa chỉ/booking đúng.','']
for t in r['turns']:
 slots=t.get('booking_slots') or {}
 lines.extend([f"## {t['case']} — lượt {t['turn']}",'',f"Khách: {t['input']}",'',f"Bot: {t.get('reply')}",'',f"Xử lý: {t.get('processing_seconds',t['seconds']):.3f}s; chờ hạn mức: {t.get('throttle_seconds',0):.3f}s; NLU error: {t.get('nlu_error')}; trạng thái: {t.get('booking_status')}; bookings: {t.get('booking_count')}",'', '```json',json.dumps({'slots':slots,'action':t.get('last_bot_action'),'qa':t.get('qa_response'),'extracted':t.get('turn_extracted_slots')},ensure_ascii=False,indent=2),'```',''])
(OUT/'transcript.md').write_text('\n'.join(lines),encoding='utf8')
matrix=json.loads((OUT/'address-matrix.json').read_text(encoding='utf8'))
with (OUT/'address-matrix.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=['case','role','input','status','kind','formatted','candidates','seconds','exception']);writer.writeheader()
 for x in matrix:
  result=x.get('result') or {};slot=result.get('slot') or {}
  writer.writerow({'case':x['case'],'role':x['role'],'input':x['input'],'status':result.get('tool_status'),'kind':slot.get('clarification_kind'),'formatted':slot.get('formatted'),'candidates':' | '.join(c.get('name') or c.get('formatted') or '' for c in slot.get('candidates',[])),'seconds':x.get('seconds'),'exception':x.get('exception')})
print(json.dumps(bench,ensure_ascii=False,indent=2))
