import sys,os,json,time
from pathlib import Path
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from src.config import settings
settings.LLM_MODE='groq'
from src.services.llm_extractor import run_llm_extractor,ExtractorServiceError
checks=[]
for label,body in [('empty',''),('malformed','{"intents":'),('array','[]'),('missing_fields','{}'),('wrong_types','{"intents":"provide_info","extracted_slots":{}}'),('unknown_intent','{"intents":["invented"],"extracted_slots":[]}'),('unknown_slot','{"intents":["provide_info"],"extracted_slots":[{"slot_name":"credit_card","value":"123"}]}'),('valid','{"intents":["chit_chat"],"primary_intent":"chit_chat","extracted_slots":[],"addressed_slots":[],"confidence":0.9}')]:
 mock=MagicMock();client=mock.return_value.__enter__.return_value
 client.chat.completions.create.return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=body))])
 context={'user_text':'xin chào','timezone':settings.SESSION_TIMEZONE,'turn_received_at':'2026-10-11T12:00:00+07:00','booking_slots':{},'last_bot_action':None}
 with patch('openai.OpenAI',mock):
  try:
   result=run_llm_extractor(context);out={'result':result}
   passed=(label=='valid' and result['intents']==['chit_chat']) or (label=='unknown_intent' and result['intents']==['unclear']) or (label=='unknown_slot' and not result['extracted_slots'])
  except ExtractorServiceError as e:out={'error_code':e.code};passed=label not in ['valid','unknown_intent','unknown_slot']
  except Exception as e:out={'exception':type(e).__name__};passed=False
 checks.append({'name':label,'passed':passed,**out})
Path(__file__).with_name('provider-validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(checks,ensure_ascii=False))
