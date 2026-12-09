"""User-configurable Chat Completions API without an SDK dependency."""
import json,re,socket,urllib.request,urllib.error,urllib.parse
from free_ai import RULES,IncompleteResult
PRESETS=[
 {'name':'Groq · 官方服务 / 有免费计划','id':'groq','url':'https://api.groq.com/openai/v1','model':'llama-3.3-70b-versatile','site':'https://console.groq.com/keys','docs':'https://console.groq.com/docs/quickstart'},
 {'name':'DeepSeek · 官方服务 / 按平台计费','id':'deepseek','url':'https://api.deepseek.com','model':'deepseek-flash','site':'https://platform.deepseek.com/api_keys','docs':'https://api-docs.deepseek.com/'},
 {'name':'硅基流动 · 模型价格以平台为准','id':'siliconflow','url':'https://api.siliconflow.cn/v1','model':'','site':'https://cloud.siliconflow.cn/account/ak','docs':'https://docs.siliconflow.cn/docs/userguide/quickstart'},
 {'name':'自定义兼容接口 / 本地接口','id':'custom','url':'','model':'','site':'','docs':''}]
def endpoint(url):
 url=url.strip().rstrip('/');parts=urllib.parse.urlsplit(url)
 if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:raise ValueError('请填写服务根地址或完整接口地址，不要在网址中填写密钥。')
 if parts.scheme!='https' and not (parts.scheme=='http' and parts.hostname in ['127.0.0.1','localhost','::1']):raise ValueError('公网接口请使用 https://，本机接口可以使用 http://。')
 if parts.path.endswith('/chat/completions'):return url
 if parts.path.strip('/') or parts.hostname=='api.deepseek.com':return url+'/chat/completions'
 return url+'/v1/chat/completions'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def request(config,messages,key=None,max_tokens=4096,json_mode=True):
 from credential_store import load_key
 key=load_key(urllib.parse.urlsplit(config.get("api_url","")).hostname) if key is None else key;url=endpoint(config.get('api_url',''));model=config.get('api_model','').strip()
 if not model:raise ValueError('请输入模型名称，或从服务商获取模型列表。')
 headers={'Content-Type':'application/json','User-Agent':'AGEssay4/1.6.0'}
 if key:headers['Authorization']='Bearer '+key
 body={'model':model,'messages':messages,'stream':False,'max_tokens':max_tokens,'temperature':.2}
 if json_mode:body['response_format']={'type':'json_object'}
 if config.get('api_provider')=='deepseek':body['thinking']={'type':'disabled'}
 req=urllib.request.Request(url,data=json.dumps(body,ensure_ascii=False).encode(),headers=headers,method='POST')
 try:
  with urllib.request.build_opener(NoRedirect()).open(req,timeout=int(config.get('timeout_seconds',90))) as response:raw=response.read(2_000_001)
 except urllib.error.HTTPError as e:
  messages={401:'API Key 无效或已失效',403:'账号或模型没有访问权限',402:'服务商余额或额度不足',404:'接口地址或模型名称不正确',429:'调用太快或免费额度已用完'}
  raise ValueError(messages.get(e.code,'接口调用失败')+f'（HTTP {e.code}）。请检查 AI 接入设置。') from None
 except (urllib.error.URLError,TimeoutError,socket.timeout):raise ValueError('无法连接该 API，或请求超时。请检查网络与地址。') from None
 if len(raw)>2_000_000:raise ValueError('API 返回内容过大。')
 try:
  data=json.loads(raw);choice=data['choices'][0];content=choice['message'].get('content')
  if not isinstance(content,str) or not content.strip():raise IncompleteResult('API 没有返回正文。')
  return content,data
 except (KeyError,IndexError,TypeError,json.JSONDecodeError):raise IncompleteResult('接口返回格式不是 Chat Completions。') from None

def parse_json(text):
 text=re.sub(r'<think>.*?</think>','',text,flags=re.S).strip()
 if text.startswith('```'):text=re.sub(r'^```(?:json)?\s*|\s*```$','',text,flags=re.I).strip()
 try:return json.loads(text)
 except json.JSONDecodeError:
  start=text.find('{')
  if start>=0:
   try:obj,end=json.JSONDecoder().raw_decode(text[start:]);return obj
   except json.JSONDecodeError:pass
  raise IncompleteResult('AI 结果截断或格式不完整。') from None

def grade(config,payload,progress=None):
 from core import validate_grade
 from scoring_knowledge import enrich,FEEDBACK_RULES,evidence_filter,prepare_api
 data=enrich(payload);data['reference']=str(data.get('reference',''))[:4500];data['rubric']=str(data.get('rubric',''))[:3000];data['word_count']=len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?",data.get('text','')))
 if not data.get('text','').strip():raise ValueError('请先输入作答文字。')
 if len(json.dumps(data,ensure_ascii=False))>55000:raise ValueError('作答或参考内容太长，请缩短后重试。')
 data['knowledge_understanding']=prepare_api(config,payload,progress)
 for attempt in range(2):
  if progress:progress('正在使用自己的 API 批改…' if not attempt else '结果不完整，正在请求一次精简重试…')
  try:
   rules=RULES+FEEDBACK_RULES+(' Previous output was incomplete. Return a compact complete JSON with up to 3 concrete non-spelling errors per category; still include ALL spelling errors and required spelling_assessment.' if attempt else '')
   text,response=request(config,[{'role':'system','content':rules},{'role':'user','content':json.dumps(data,ensure_ascii=False)}],max_tokens=8192 if attempt else 6144,json_mode=config.get('api_json_mode',True))
   result=parse_json(text)
   if not isinstance(result,dict) or not result.get('review') or not result.get('rewrite'):raise IncompleteResult('评语或修改稿缺失。')
   if payload.get('module')=='翻译' and not isinstance(result.get('accuracy'),str):raise IncompleteResult('译文准确度缺失。')
   if payload.get('grading_strength')=='weak' and not isinstance(result.get('weak_assessment'),dict):raise IncompleteResult('弱模式调整依据缺失。')
   if payload.get('ignore_spelling') and not isinstance(result.get('spelling_assessment'),dict):raise IncompleteResult('拼写 15% 分项缺失。')
   result=validate_grade(result);result=evidence_filter(result,payload['text']);result['knowledge_check']=data['knowledge_understanding'];result['engine']='自定义 API · '+config['api_model'];result['provider']=config.get('api_provider','custom');result['word_count']=data['word_count'];result['ignore_spelling']=bool(data.get('ignore_spelling'));return result
  except IncompleteResult:
   if attempt:raise ValueError('API 两次返回不完整结果，未保存分数。请尝试其他模型。') from None

def test_connection(config,key=None):
 text,data=request(config,[{'role':'user','content':'Reply with OK only.'}],key,32,False)
 return {'available':True,'message':'真实调用成功 · '+str(data.get('model',config['api_model'])),'sample':text[:80]}
def models(config,key=None):
 from credential_store import load_key
 key=load_key(urllib.parse.urlsplit(config.get("api_url","")).hostname) if key is None else key;url=endpoint(config['api_url']).rsplit('/chat/completions',1)[0]+'/models';headers={'User-Agent':'AGEssay4/1.6.0'}
 if key:headers['Authorization']='Bearer '+key
 try:
  with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,headers=headers),timeout=20) as r:rows=json.loads(r.read(1_000_000)).get('data',[])
  return sorted(str(x['id']) for x in rows if isinstance(x,dict) and x.get('id'))
 except Exception:raise ValueError('无法获取模型列表。可以在服务商控制台复制模型名称后手动填写。') from None
