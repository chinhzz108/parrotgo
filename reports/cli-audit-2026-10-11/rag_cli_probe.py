import os,sys,json,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
OUT=Path(__file__).parent;os.environ['PERSISTENT_DB_PATH']=str(OUT/'rag-cli-default.db')
from src.cli.runner import SessionRunner
rows=[]
for index,q in enumerate(['Có xe 16 chỗ không?','Xe có chở đồ dễ cháy không?','Mang mèo trong lồng được không?','Có những loại xe nào?']):
 runner=SessionRunner('0000012345','RAG CLI probe',db_path=str(OUT/f'rag-cli-{index}.db'))
 with patch('src.core.nodes.extractor.run_llm_extractor',return_value={'intents':['ask_question'],'primary_intent':'ask_question','extracted_slots':[],'addressed_slots':[],'clarification_response':None,'confidence':1.0}):
  tick=time.perf_counter();reply=runner.handle_turn(q);s=runner.graph.get_state({'configurable':{'thread_id':runner.session_id}}).values
  rows.append({'input':q,'reply':reply,'seconds':time.perf_counter()-tick,'qa':s.get('qa_response'),'mode':'actual CLI graph / synthetic question NLU / real persistent RAG'})
(OUT/'rag-cli-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(rows,ensure_ascii=False))
