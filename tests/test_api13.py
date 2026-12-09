from pathlib import Path
import os,sys,tempfile,json,unittest,threading
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'source'))
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import api_client,credential_store,horde_ai,core
from PySide6.QtWidgets import QApplication,QWidget,QLineEdit
from ai_setup import AISetupDialog
app=QApplication.instance() or QApplication([])
class API13(unittest.TestCase):
 def test_encrypted_key_host_scope(self):
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'secret.json'
   with patch('credential_store.path',return_value=path):
    secret='synthetic-secret-do-not-use';credential_store.save_key(secret,'example.test');self.assertNotIn(secret,path.read_text());self.assertEqual(credential_store.load_key('example.test'),secret);self.assertEqual(credential_store.load_key('other.test'),'');credential_store.clear_key();self.assertFalse(path.exists())
 def test_url_normalization(self):
  self.assertEqual(api_client.endpoint('https://api.groq.com/openai/v1/'),'https://api.groq.com/openai/v1/chat/completions');self.assertEqual(api_client.endpoint('https://api.deepseek.com'),'https://api.deepseek.com/chat/completions')
  for url in ['http://example.test','https://example.test?key=secret','https://user:pass@example.test']:
   with self.assertRaises(ValueError):api_client.endpoint(url)
 def test_real_protocol_retry_models(self):
  captured=[]
  class Handler(BaseHTTPRequestHandler):
   def do_GET(self):
    data=json.dumps({'data':[{'id':'fixture-model'}]}).encode();self.send_response(200);self.end_headers();self.wfile.write(data)
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));captured.append((self.path,self.headers.get('Authorization'),body))
    result={'score':11,'review':'Concrete test feedback','rewrite':'Students receive useful advice.'}
    if body['messages'][0]['content'].startswith('AGEssay4 knowledge check'):content=json.dumps({'scale_max':15,'anchors':[2,5,8,11,14],'method':'holistic','understanding':'总体评分、档内给整数，不机械扣分，不人为拉分。'})
    else:content='{"score":11' if len(captured)==2 else json.dumps(result)
    data=json.dumps({'model':'fixture-model','choices':[{'message':{'content':content}}]}).encode();self.send_response(200);self.end_headers();self.wfile.write(data)
   def log_message(self,*a):pass
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  cfg={'api_url':f'http://127.0.0.1:{server.server_port}/v1','api_model':'fixture-model','timeout_seconds':10}
  try:
   with patch('credential_store.load_key',return_value='synthetic-key'):
    result=api_client.grade(cfg,{'module':'作文','text':'Students recieve useful advice.'});self.assertEqual(result['score'],11);self.assertEqual(len(captured),3);self.assertEqual(captured[0][1],'Bearer synthetic-key');self.assertEqual(api_client.models(cfg),['fixture-model']);self.assertTrue(api_client.test_connection(cfg)['available']);self.assertEqual(result['knowledge_check']['method'],'holistic')
  finally:server.shutdown();server.server_close()
 def test_free_aggregate_never_fakes_partial(self):
  knowledge=json.dumps({'scale_max':15,'anchors':[2,5,8,11,14],'method':'holistic','understanding':'总体评分，不机械扣分。'})
  stages=[knowledge,json.dumps({'score':10,'review':'Targeted feedback'}),json.dumps({'score_reason':'结合本文说明具体分数依据','task_review':'结合本题说明任务完成情况','language_review':'引用原文说明语言准确程度'}),json.dumps({'grammar':[{'original':'can helps','correction':'can help','reason':'modal verb'}]}),'Reading can help students learn.']
  with patch('horde_ai.select_model',return_value='fixture'),patch('horde_ai.generate',side_effect=stages):
   result=horde_ai.grade({'module':'作文','text':'Reading can helps students learn.'});self.assertEqual(result['score'],10);self.assertTrue(result['grammar']);self.assertIn('AI Horde',result['engine'])
  with patch('horde_ai.select_model',return_value='fixture'),patch('horde_ai.generate',side_effect=[stages[0],ValueError('Failed')]):
   with self.assertRaises(ValueError):horde_ai.grade({'text':'An essay.'})
 def test_free_translation_missing_accuracy_retries_once(self):
  stages=[json.dumps({'scale_max':15,'anchors':[2,5,8,11,14],'method':'holistic','understanding':'总体评分。'}),json.dumps({'score':9,'review':'test'}),json.dumps({'score':9,'review':'test','accuracy':'信息有漏译'}),json.dumps({'score_reason':'结合本文说明具体分数依据','task_review':'结合本题说明任务完成情况','language_review':'引用原文说明语言准确程度'}),'{}','Start of Spring marks the beginning of spring.']
  with patch('horde_ai.select_model',return_value='fixture'),patch('horde_ai.generate',side_effect=stages) as generate:
   result=horde_ai.grade({'module':'翻译','text':'Spring start.'});self.assertEqual(result['accuracy'],'信息有漏译');self.assertEqual(generate.call_count,6)
 def test_dialog_modes_and_secret_not_config(self):
  class Host(QWidget):
   def run(self,fn,success,done,error):
    try:success(fn())
    except Exception as e:error(str(e))
    finally:done()
  with tempfile.TemporaryDirectory() as td:
   cfg={**core.config(),'database_path':td+'/db.sqlite3','api_url':'','api_model':'','ai_mode':'horde_free'};saved=[]
   with patch('core.config',return_value=cfg),patch('core.save_config',side_effect=lambda c:saved.append(dict(c))),patch('credential_store.path',return_value=Path(td)/'secret.json'):
    host=Host();dialog=AISetupDialog(host);self.assertTrue(dialog.free.isChecked());dialog.own.setChecked(True);self.assertEqual(dialog.stack.currentIndex(),1);dialog.provider.setCurrentIndex(1);dialog.key.setText('synthetic-private-key');self.assertEqual(dialog.key.echoMode(),QLineEdit.Password);dialog.save_settings();self.assertEqual(saved[-1]['ai_mode'],'own_api');self.assertNotIn('synthetic-private-key',json.dumps(saved));self.assertTrue(credential_store.has_key());self.assertTrue(dialog.key.text()=='')
if __name__=='__main__':unittest.main()
