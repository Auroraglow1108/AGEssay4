"""Public anonymous adapter. No embedded API keys, paid fallback, or auth bypass."""
import json,re,urllib.request,urllib.error,socket,time
from server import SCHEMA
URL='https://text.pollinations.ai'
MODEL='openai-fast'
RULES=SCHEMA+''' Use supplied word_count exactly. Do not output reasoning or Markdown. In review, provide 4 clearly labeled Chinese paragraphs about task completion, structure/cohesion, language and scoring reasons. Quote actual phrases from this submission and connect each judgement to evidence; never invent quotes. For a normal-length essay aim for 450-750 Chinese characters; for short submissions explain the concrete omissions instead of padding. Give specific strengths, weaknesses, why this band rather than the next, and 3 prioritized actionable improvements. Avoid generic template praise. Error objects should contain original (verbatim excerpt), correction and reason in Chinese. Distinguish genuine errors from optional style improvements; do not penalize style preferences. Suggestions must address this prompt and this student's actual ideas. Translation must compare each Chinese information unit and report accuracy, omissions, mistranslations, additions, grammar and unnatural expressions. A rewrite is a learning example, not an official answer; preserve the student's intended meaning without inventing facts. If ignore_spelling is true, report ALL spelling errors normally, but return spelling_assessment: {non_spelling_score: number 0..15 assessed with spelling normalized and everything else unchanged, ordinary_spelling_deduction: number 0..15 equal to the deduction spelling would warrant normally, reason: Chinese explanation grounded in actual spelling}. The client computes final score by subtracting only 0.15 times ordinary_spelling_deduction. Ten misspellings have the impact of 1.5 equivalent errors, not 1.5 score points; never penalize the same spelling again as grammar. Return all named arrays even if empty. Keep the JSON under 3500 output tokens, prioritizing concrete feedback. Reference can be abbreviated and is only supporting context.'''
from strength_policy import RULES as STRENGTH_RULES
RULES+=STRENGTH_RULES

def health():
 try:
  with urllib.request.urlopen(URL+'/models',timeout=6) as r:data=json.loads(r.read(200000))
  return {'available':isinstance(data,(list,dict)),'message':'接口可连接 · 额度待确认'}
 except Exception:return {'available':False,'message':'免费 AI 暂时无法连接'}
def grade(payload,timeout=90):
 request_data=dict(payload);request_data['word_count']=len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?",request_data.get('text','')))
 if not request_data.get('text','').strip():raise ValueError('请先输入英文。')
 if len(json.dumps(request_data,ensure_ascii=False))>55000:raise ValueError('练习或参考内容过长，请缩短后重试。')
 request_data['reference']=str(request_data.get('reference',''))[:4500]
 request_data['rubric']=str(request_data.get('rubric',''))[:3000]
 deadline=time.monotonic()+timeout*2
 last_error=None
 for attempt in range(2):
  try:
   result=_request(request_data,min(timeout,max(1,deadline-time.monotonic())),attempt)
   from core import validate_grade
   return validate_grade(result)
  except (ValueError,KeyError,IndexError,TypeError,json.JSONDecodeError) as e:
   last_error=e
   if not isinstance(e,IncompleteResult):raise
 raise ValueError('AI 两次返回未完成的结果，未保存分数。请保存练习后稍后重试。') from last_error

class IncompleteResult(ValueError):pass
def _request(request_data,timeout,attempt):
 rules=RULES+(' Previous generation was truncated. Produce a complete compact JSON; use at most 6 representative errors per category and 400 Chinese characters in review.' if attempt else '')
 body={'model':MODEL,'messages':[{'role':'system','content':rules},{'role':'user','content':json.dumps(request_data,ensure_ascii=False)}],'stream':False,'private':True,'store':False,'temperature':0.2,'reasoning_effort':'low','max_tokens':8192 if not attempt else 12288,'response_format':{'type':'json_object'}}
 req=urllib.request.Request(URL+'/openai',data=json.dumps(body,ensure_ascii=False).encode(),headers={'Content-Type':'application/json','User-Agent':'AGEssay/1.1.0'},method='POST')
 try:
  with urllib.request.urlopen(req,timeout=timeout) as r:raw=r.read(2_000_001)
 except urllib.error.HTTPError as e:
  if e.code==402:raise ValueError('免费服务额度暂时不可用（HTTP 402）。编辑内容不会清空，请保存练习；需要等待额度恢复或接入正式服务。') from e
  message='免费服务繁忙或额度受限，请稍后重试。' if e.code==429 else '免费服务暂时停止匿名访问，请等待软件更新。' if e.code in [401,403,404,410] else '免费 AI 服务暂时不可用，请稍后重试。'
  raise (IncompleteResult(message+f'（HTTP {e.code}）') if e.code in [500,502,503,504] else ValueError(message+f'（HTTP {e.code}）')) from e
 except (urllib.error.URLError,TimeoutError,socket.timeout) as e:raise ValueError('无法连接免费 AI，或响应超时。请保存练习后稍后重试。') from e
 if len(raw)>2_000_000:raise ValueError('AI 返回数据过大。')
 try:
  response=json.loads(raw);choice=response['choices'][0]
  content=(choice['message'].get('content') or '').strip()
  if content.startswith('```'):content=re.sub(r'^```(?:json)?\s*|\s*```$','',content,flags=re.I).strip()
  try:result=json.loads(content)
  except json.JSONDecodeError as e:raise IncompleteResult('生成被截断或 JSON 格式不完整') from e
  # Some providers mark length even when the required JSON is complete. Validate it.
  if not isinstance(result,dict):raise IncompleteResult('AI 结果不是对象。')
  if not isinstance(result.get('review'),str) or not result.get('review','').strip() or not isinstance(result.get('rewrite'),str) or not result.get('rewrite','').strip():raise IncompleteResult('批改评语或修改稿缺失')
  if request_data.get('module')=='翻译':
   nested=result.get('translation',{})
   if not isinstance(result.get('accuracy'),str) and isinstance(nested,dict) and isinstance(nested.get('accuracy'),str):result['accuracy']=nested['accuracy']
   if not isinstance(result.get('accuracy'),str):raise IncompleteResult('译文准确度缺失')
  result['engine']='Pollinations · '+str(response.get('model','匿名模型'))
  result['provider']='Pollinations 免费匿名接口';result['word_count']=request_data['word_count'];result['ignore_spelling']=bool(request_data.get('ignore_spelling'))
  return result
 except (KeyError,IndexError,TypeError,json.JSONDecodeError) as e:raise IncompleteResult('AI 返回格式不完整') from e
