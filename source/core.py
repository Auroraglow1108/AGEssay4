from pathlib import Path
import os,sys,json,sqlite3,datetime,re,urllib.request,urllib.error,base64
from contextlib import contextmanager,closing
ROOT=Path(os.environ.get('AGESSAY_HOME') or (Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData/Local'))/'AGEssay4'))
ROOT.mkdir(parents=True,exist_ok=True)
DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
RESOURCE=Path(getattr(sys,'_MEIPASS',Path(__file__).parent.parent))
def config():
 p=DATA/'config.json'
 defaults={'service_url':'','client_token':'','timeout_seconds':90,'materials_dir':str(ROOT/'materials'),'database_path':str(DATA/'ageessay.sqlite3'),'theme':'midnight','ai_mode':'gateway','api_url':'','api_model':'','api_provider':'groq','api_json_mode':True,'ai_show_on_startup':True}
 release_file=RESOURCE/'release.json'
 release={}
 if release_file.exists():
  release=json.loads(release_file.read_text(encoding='utf-8-sig'))
  defaults['service_url']=release.get('service_url','')
  defaults['client_token']=release.get('gateway_token','')
  defaults['ai_mode']=release.get('ai_mode','gateway')
 if p.exists():
  saved=json.loads(p.read_text(encoding='utf-8-sig'))
  defaults.update(saved)
  # Upgrade previously installed copies with blank placeholders automatically.
  if (saved.get('ai_mode','gateway')=='gateway' and not saved.get('service_url','').strip()) or (saved.get('ai_mode')=='pollinations_free' and saved.get('service_url','').rstrip('/')=='https://text.pollinations.ai'):
   defaults['service_url']=release.get('service_url','')
   defaults['client_token']=release.get('gateway_token','')
   defaults['ai_mode']=release.get('ai_mode','gateway')
  elif 'ai_mode' not in saved:
   defaults['ai_mode']='gateway'
 return defaults
def save_config(c): (DATA/'config.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
@contextmanager
def connection():
 p=Path(config()['database_path']); p.parent.mkdir(parents=True,exist_ok=True)
 c=sqlite3.connect(p,timeout=20); c.row_factory=sqlite3.Row
 c.execute('PRAGMA journal_mode=WAL')
 c.execute('CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY,module TEXT,title TEXT,prompt TEXT,reference TEXT,question_file TEXT,reference_file TEXT,rubric_file TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,date TEXT,module TEXT,title TEXT,prompt TEXT,original TEXT,score REAL,result TEXT)')
 if 'owner_id' not in {r[1] for r in c.execute('PRAGMA table_info(records)')}:c.execute('ALTER TABLE records ADD COLUMN owner_id INTEGER NOT NULL DEFAULT 0')
 from accounts import ensure_schema
 ensure_schema(c)
 try:
  yield c
  c.commit()
 except Exception:
  c.rollback();raise
 finally:c.close()
def questions(module=None,search=''):
 with connection() as c:
  return [dict(x) for x in c.execute('SELECT * FROM questions WHERE (? IS NULL OR module=?) AND (title LIKE ? OR prompt LIKE ?) ORDER BY id',(module,module,'%'+search+'%','%'+search+'%'))]
def records():
 from accounts import owner_id
 with connection() as c: return [dict(x) for x in c.execute('SELECT * FROM records WHERE owner_id=? ORDER BY id DESC',(owner_id(),))]
def save_record(module,title,prompt,original,result):
 from accounts import owner_id
 with connection() as c:
  cur=c.execute('INSERT INTO records(date,module,title,prompt,original,score,result,owner_id) VALUES(?,?,?,?,?,?,?,?)',(datetime.datetime.now().isoformat(timespec='seconds'),module,title,prompt,original,result.get('score'),json.dumps(result,ensure_ascii=False),owner_id()));return cur.lastrowid
def extract(path):
 p=Path(path)
 if p.suffix.lower()=='.pdf':
  import fitz
  with fitz.open(p) as doc: return '\n'.join(page.get_text(clip=page.rect) for page in doc)
 if p.suffix.lower()=='.docx':
  from docx import Document
  doc=Document(p); return '\n'.join([x.text for x in doc.paragraphs]+[' | '.join(cell.text for cell in row.cells) for t in doc.tables for row in t.rows])
 raw=p.read_bytes()
 for enc in ['utf-8-sig','gb18030','utf-16']:
  try: return raw.decode(enc)
  except UnicodeError: pass
 raise ValueError('文件编码无法识别：'+p.name)
def import_materials(folder):
 root=Path(folder); count=0
 if not root.exists(): raise ValueError('资料目录不存在')
 with connection() as c:
  for module in ['作文','翻译']:
   for q in sorted(root.rglob('01_题面.pdf')):
    if module not in q.parts: continue
    refs=list(q.parent.glob('02_*')); rub=list(q.parent.glob('03_*'))
    key=module+'_'+q.parent.name
    text=extract(q).strip()
    # Clipped PDFs can retain hidden source text. Keep the actual visible prompt area.
    if module=='作文':
     text=re.split(r'Part\s*II\s*Listening',text,flags=re.I)[0]
    else:
     marker=re.search(r'Part\s*IV\s*Translation',text,re.I)
     if marker: text=text[marker.start():]
    if len(text)<35: text=''
    c.execute('INSERT OR IGNORE INTO questions VALUES(?,?,?,?,?,?,?,?)',(key,module,q.parent.name,text,'',str(q),str(refs[0]) if refs else '',str(rub[0]) if rub else ''))
    count+=1
  # Additional individual documents remain searchable; their full text is retained for manual use.
  known={r[0] for r in c.execute('SELECT question_file FROM questions')}
  for p in root.rglob('*'):
   if not p.is_file() or p.suffix.lower() not in ['.pdf','.docx','.txt'] or str(p) in known: continue
   if p.name.startswith(('00_','02_','使用说明')): continue
   module='翻译' if '翻译' in str(p) else '作文'
   text=extract(p).strip()
   c.execute('INSERT OR IGNORE INTO questions VALUES(?,?,?,?,?,?,?,?)',(str(p),module,p.stem,text,'',str(p),'',''));count+=1
 return count
RUBRIC='采用 CET-4 作文/翻译 15 分原始评分：13–15 分，10–12 分，7–9 分，4–6 分，1–3 分；空白或完全无关为 0 分。按内容、语言准确性、连贯性整体评定。此处原始分不直接换算为报道分。'
def band(score):
 return '13–15 分档' if score>=13 else '10–12 分档' if score>=10 else '7–9 分档' if score>=7 else '4–6 分档' if score>=4 else '1–3 分档' if score>0 else '0 分'
def spellcheck(text):
 from spellchecker import SpellChecker
 checker=SpellChecker(language='en',distance=1)
 checker.word_frequency.load_words(['cet','ageessay','wechat','china','chinese','beijing','shanghai','internet','ai'])
 found=[]
 for match in re.finditer(r"[A-Za-z]+(?:'[A-Za-z]+)?",text):
  word=match.group()
  if len(word)<2 or word.isupper() or checker.known([word.lower()]): continue
  options=sorted(checker.candidates(word.lower()) or [])[:5]
  found.append({'word':word,'start':match.start(),'end':match.end(),'suggestions':options})
 return found
def ocr(path,engine=None):
 from ocr_review import recognize
 return recognize(path,'mixed',engine)['text']

def ocr_detailed(path,language='en'):
 from ocr_review import recognize
 return recognize(path,language)

def ocr_prompt(path,language='en'):
 from prompt_ocr import recognize
 return recognize(path,language)

def grade(payload,progress=None):
 request=dict(payload)
 if request.get('ignore_spelling'):request['spelling_impact_factor']=.15
 result=_grade(request,progress)
 if request.get('ignore_spelling'):
  from spelling_policy import apply
  result=apply(result,request)
 from strength_policy import apply as apply_strength
 return apply_strength(result,request)

def _grade(payload,progress=None):
 c=config()
 if c.get('ai_mode')=='horde_free':
  from horde_ai import grade as horde_grade
  return horde_grade(payload,progress=progress)
 if c.get('ai_mode')=='own_api':
  from api_client import grade as api_grade
  return api_grade(c,payload,progress)
 if c.get('ai_mode')=='pollinations_free':
  from free_ai import grade as free_grade
  return validate_grade(free_grade(payload,c['timeout_seconds']))
 url=c['service_url'].strip()
 if not url: raise ValueError('联网批改服务尚未接通。练习可以保存，拼写检查和本地 OCR 可以使用。发行版尚未连接正式批改服务，请联系软件提供者更新。')
 headers={'Content-Type':'application/json'}
 if c.get('client_token'): headers['Authorization']='Bearer '+c['client_token']
 req=urllib.request.Request(url.rstrip('/')+'/v1/grade',data=json.dumps(payload,ensure_ascii=False).encode(),headers=headers,method='POST')
 try:
  with urllib.request.urlopen(req,timeout=c['timeout_seconds']) as r: raw=r.read(2_000_001)
 except urllib.error.HTTPError as e: raise ValueError('批改服务返回错误：HTTP '+str(e.code)) from e
 except (urllib.error.URLError,TimeoutError) as e: raise ValueError('暂时无法连接批改服务，请检查网络或稍后重试。') from e
 if len(raw)>2_000_000: raise ValueError('服务返回数据过大')
 result=json.loads(raw)
 return validate_grade(result)
def validate_grade(result):
 if not isinstance(result,dict):raise ValueError('批改结果不是 JSON 对象')
 score=result.get('score')
 if isinstance(score,bool) or not isinstance(score,(int,float)) or not 0<=score<=15 or int(score)!=score: raise ValueError('服务返回无效分数，需要 0–15 的具体整数分')
 if not isinstance(result.get('review'),str) or not isinstance(result.get('rewrite'),str): raise ValueError('批改结果缺少评语或修改稿')
 for key in ['spelling','grammar','content','expression','suggestions','omissions','mistranslations','additions']:
  if not isinstance(result.get(key,[]),list) or any(not isinstance(x,(str,dict)) for x in result.get(key,[])): raise ValueError('批改结果格式错误：'+key)
 result['band']=band(score);result.setdefault('engine','联网 AI');return result
def backup(path):
 if Path(path).resolve()==Path(config()['database_path']).resolve():raise ValueError('备份必须保存到新文件，不能覆盖当前数据库。')
 with connection() as c:
  with closing(sqlite3.connect(path)) as target: c.backup(target)
def restore(path):
 if Path(path).resolve()==Path(config()['database_path']).resolve():raise ValueError('请选择备份文件，当前数据库无需恢复到自身。')
 with closing(sqlite3.connect(path)) as c:
  if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('备份数据库损坏')
  tables={x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  if not {'questions','records'}.issubset(tables): raise ValueError('不是 AGEssay 数据库备份')
  for table,needed in [('questions',{'id','module','title','prompt','reference','question_file','reference_file','rubric_file'}),('records',{'id','date','module','title','prompt','original','score','result'})]:
   cols={r[1] for r in c.execute('PRAGMA table_info('+table+')')}
   if not needed.issubset(cols): raise ValueError('备份版本不兼容')
  with connection() as dest: c.backup(dest)

def rubric_for(question):
 path=question.get('rubric_file','')
 if not path or not Path(path).exists():return RUBRIC
 from html.parser import HTMLParser
 class Reader(HTMLParser):
  def __init__(self):super().__init__();self.parts=[];self.skip=False
  def handle_starttag(self,tag,attrs):
   if tag in ['style','script']:self.skip=True
  def handle_endtag(self,tag):
   if tag in ['style','script']:self.skip=False
  def handle_data(self,data):
   if not self.skip and data.strip():self.parts.append(data.strip())
 parser=Reader();parser.feed(Path(path).read_text(encoding='utf-8-sig'));return RUBRIC+'\n'+'\n'.join(parser.parts)[:14000]

def service_health(url=None,token=None):
 c=config()
 if url is None and c.get('ai_mode')=='horde_free':
  from horde_ai import health
  return health()
 if url is None and c.get('ai_mode')=='own_api':
  try:
   from api_client import models
   rows=models(c);return {'available':bool(rows),'message':'API 可连接 · 具体模型请用连接测试确认'}
  except Exception:return {'available':False,'message':'API 暂时无法连接，请检查设置'}
 if url is None and c.get('ai_mode')=='pollinations_free':
  from free_ai import health
  return health()
 url=(url if url is not None else c['service_url']).strip()
 if not url:return {'available':False,'message':'服务尚未配置'}
 headers={}
 token=token if token is not None else c.get('client_token','')
 if token:headers['Authorization']='Bearer '+token
 req=urllib.request.Request(url.rstrip('/')+'/health',headers=headers)
 try:
  with urllib.request.urlopen(req,timeout=6) as response:
   data=json.loads(response.read(32000))
  return {'available':data.get('configured') is True,'message':'AI 服务已连接' if data.get('configured') is True else '服务端尚未配置模型'}
 except Exception:
  return {'available':False,'message':'暂时无法连接 AI 服务'}
