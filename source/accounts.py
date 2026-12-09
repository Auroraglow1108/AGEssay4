"""Local accounts: salted password hashes and per-account practice ownership."""
import hashlib,hmac,secrets,time,re
_session=None
ITERATIONS=600_000
def ensure_schema(conn):
 conn.execute('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE NOT NULL,display_name TEXT NOT NULL,salt TEXT NOT NULL,password_hash TEXT NOT NULL,avatar TEXT NOT NULL DEFAULT "",failed INTEGER NOT NULL DEFAULT 0,locked_until REAL NOT NULL DEFAULT 0)')
def owner_id():return _session or 0
def logout(forget=False):
 global _session
 old_user=_session;_session=None
 if forget:
  import core
  session_path().unlink(missing_ok=True)
  if old_user:
   with core.connection() as conn:
    conn.execute('CREATE TABLE IF NOT EXISTS login_sessions(user_id INTEGER PRIMARY KEY,token_hash TEXT NOT NULL)')
    conn.execute('DELETE FROM login_sessions WHERE user_id=?',(old_user,))

def password_hash(password,salt):return hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),bytes.fromhex(salt),ITERATIONS).hex()
def validate_password(password):
 if not isinstance(password,str) or not 8<=len(password)<=128:raise ValueError('密码请使用 8 至 128 个字符。')
def register(username,name,password,remember=False):
 import core
 global _session
 username=username.strip();name=name.strip() or username
 if not re.fullmatch(r'[\w\-\u4e00-\u9fff]{3,32}',username):raise ValueError('账号名需 3 至 32 个汉字、字母、数字或下划线。')
 if len(name)>32:raise ValueError('显示名称最多 32 个字符。')
 validate_password(password);salt=secrets.token_hex(32);hashed=password_hash(password,salt)
 with core.connection() as conn:
  if conn.execute('SELECT 1 FROM users WHERE username=?',(username,)).fetchone():raise ValueError('此账号名已存在，请登录或使用其他名字。')
  first=conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]==0
  cur=conn.execute('INSERT INTO users(username,display_name,salt,password_hash) VALUES(?,?,?,?)',(username,name,salt,hashed));uid=cur.lastrowid
  if first:conn.execute('UPDATE records SET owner_id=? WHERE owner_id=0',(uid,))
 _session=uid
 if remember:remember_session()
 return current()
def login(username,password,remember=False):
 import core
 global _session
 message=None;uid=None
 with core.connection() as conn:
  row=conn.execute('SELECT * FROM users WHERE username=?',(username.strip(),)).fetchone()
  if row and row['locked_until']>time.time():message='尝试次数较多，请等待 30 秒后重试。'
  else:
   salt=row['salt'] if row else '00'*32;candidate=password_hash(password,salt)
   if not row or not hmac.compare_digest(candidate,row['password_hash']):
    if row:
     failed=row['failed']+1;conn.execute('UPDATE users SET failed=?,locked_until=? WHERE id=?',(failed,time.time()+30 if failed>=5 else 0,row['id']))
    message='账号或密码不正确。'
   else:uid=row['id'];conn.execute('UPDATE users SET failed=0,locked_until=0 WHERE id=?',(uid,))
 if message:raise ValueError(message)
 _session=uid
 if remember:remember_session()
 return current()
def current():
 import core
 if _session is None:return None
 with core.connection() as conn:
  row=conn.execute('SELECT id,username,display_name,avatar FROM users WHERE id=?',(_session,)).fetchone()
 return dict(row) if row else None
def update_profile(name,avatar_path=None,current_password='',new_password=''):
 import core
 from pathlib import Path
 user=current()
 if not user:raise ValueError('请先登录。')
 name=name.strip()
 if not name or len(name)>32:raise ValueError('显示名称需 1 至 32 个字符。')
 salt=hashed=None
 if new_password:
  validate_password(new_password)
  with core.connection() as conn:row=conn.execute('SELECT salt,password_hash FROM users WHERE id=?',(user['id'],)).fetchone()
  if not hmac.compare_digest(password_hash(current_password,row['salt']),row['password_hash']):raise ValueError('当前密码不正确。')
  salt=secrets.token_hex(32);hashed=password_hash(new_password,salt)
 avatar=user['avatar']
 if avatar_path:
  from PIL import Image,ImageOps
  path=Path(avatar_path)
  if path.stat().st_size>25_000_000:raise ValueError('头像图片请小于 25 MB。')
  folder=core.DATA/'avatars';folder.mkdir(exist_ok=True);destination=folder/(str(user['id'])+'.png');temp=folder/(str(user['id'])+'.tmp')
  with Image.open(path) as image:
   image=ImageOps.fit(ImageOps.exif_transpose(image).convert('RGB'),(400,400),method=Image.Resampling.LANCZOS);image.save(temp,format='PNG')
  temp.replace(destination);avatar=str(destination)
 with core.connection() as conn:
  conn.execute('UPDATE users SET display_name=?,avatar=? WHERE id=?',(name,avatar,user['id']))
  if new_password:
   conn.execute('UPDATE users SET salt=?,password_hash=?,failed=0,locked_until=0 WHERE id=?',(salt,hashed,user['id']))
   conn.execute('CREATE TABLE IF NOT EXISTS login_sessions(user_id INTEGER PRIMARY KEY,token_hash TEXT NOT NULL)')
   conn.execute('DELETE FROM login_sessions WHERE user_id=?',(user['id'],))
 if new_password and session_path().exists():remember_session()
 return current()


def session_path():
 import core
 return core.DATA/'login-session.json'

def remember_session():
 import core,json,base64
 from credential_store import _crypt
 user=current()
 if not user:return
 token=secrets.token_urlsafe(48)
 with core.connection() as conn:
  conn.execute('CREATE TABLE IF NOT EXISTS login_sessions(user_id INTEGER PRIMARY KEY,token_hash TEXT NOT NULL)')
  conn.execute('INSERT OR REPLACE INTO login_sessions VALUES (?,?)',(user['id'],hashlib.sha256(token.encode()).hexdigest()))
 data={'user_id':user['id'],'token':token,'database':str(__import__('pathlib').Path(core.config()['database_path']).resolve())}
 raw=base64.b64encode(_crypt(json.dumps(data).encode())).decode();path=session_path();temp=path.with_suffix('.tmp');temp.write_text(raw,encoding='ascii');temp.replace(path)

def restore_session():
 import core,json,base64
 from credential_store import _crypt
 global _session
 path=session_path()
 if not path.exists():return False
 try:
  data=json.loads(_crypt(base64.b64decode(path.read_text(encoding='ascii')),True))
  if data['database']!=str(__import__('pathlib').Path(core.config()['database_path']).resolve()):return False
  with core.connection() as conn:
   conn.execute('CREATE TABLE IF NOT EXISTS login_sessions(user_id INTEGER PRIMARY KEY,token_hash TEXT NOT NULL)')
   row=conn.execute('SELECT s.token_hash FROM login_sessions s JOIN users u ON u.id=s.user_id WHERE u.id=?',(data['user_id'],)).fetchone()
  if not row or not hmac.compare_digest(row['token_hash'],hashlib.sha256(data['token'].encode()).hexdigest()):return False
  _session=data['user_id'];return True
 except Exception:return False
