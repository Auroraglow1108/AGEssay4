package com.ageessay4.mobile;
import android.content.*;
import android.database.Cursor;
import android.database.sqlite.*;
import android.util.Base64;
import org.json.*;
import java.security.*;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

/** Mobile data is private to this installation; never imports desktop accounts. */
public class Store extends SQLiteOpenHelper {
 final Context context;final SharedPreferences prefs;
 public Store(Context c){super(c,"ageessay4.db",null,1);context=c;prefs=c.getSharedPreferences("settings",0);}
 public void onCreate(SQLiteDatabase d){
  d.execSQL("CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,name TEXT,salt TEXT,hash TEXT,avatar TEXT DEFAULT '')");
  d.execSQL("CREATE TABLE records(id INTEGER PRIMARY KEY,owner INTEGER,module TEXT,title TEXT,prompt TEXT,original TEXT,result TEXT,date TEXT)");
  d.execSQL("CREATE TABLE custom_questions(id INTEGER PRIMARY KEY,module TEXT,title TEXT,prompt TEXT)");
 }
 public void onUpgrade(SQLiteDatabase d,int a,int b){}
 public long owner(){long id=prefs.getLong("owner",0);if(id>0&&user(id)==null){prefs.edit().remove("owner").apply();return 0;}return id;}
 public JSONObject user(long id){try(Cursor c=getReadableDatabase().rawQuery("SELECT id,username,name,avatar FROM users WHERE id=?",new String[]{""+id})){return c.moveToFirst()?row(c):null;}}
 public static JSONObject row(Cursor c){JSONObject r=new JSONObject();try{for(int i=0;i<c.getColumnCount();i++)r.put(c.getColumnName(i),c.getString(i));}catch(Exception ignored){}return r;}
 static String password(char[] password,byte[] salt)throws Exception{PBEKeySpec p=new PBEKeySpec(password,salt,150000,256);try{return Base64.encodeToString(SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(p).getEncoded(),Base64.NO_WRAP);}finally{p.clearPassword();java.util.Arrays.fill(password,'\0');}}
 public long register(String username,String name,String password)throws Exception{
  if(!username.matches("[A-Za-z0-9_]{3,32}")||password.length()<8)throw new Exception("账号需为 3–32 位字母、数字或下划线，密码至少 8 位。");
  byte[] salt=new byte[24];new SecureRandom().nextBytes(salt);ContentValues v=new ContentValues();v.put("username",username);v.put("name",name.trim().isEmpty()?username:name);v.put("salt",Base64.encodeToString(salt,Base64.NO_WRAP));v.put("hash",password(password.toCharArray(),salt));long id=getWritableDatabase().insert("users",null,v);if(id<0)throw new Exception("这个账号已经存在。");prefs.edit().putLong("owner",id).apply();return id;
 }
 public long login(String username,String password)throws Exception{
  long locked=prefs.getLong("login_locked",0);if(System.currentTimeMillis()<locked)throw new Exception("尝试次数较多，请稍后再试。");
  try(Cursor c=getReadableDatabase().rawQuery("SELECT id,salt,hash FROM users WHERE username=?",new String[]{username})){
   if(c.moveToFirst()&&MessageDigest.isEqual(c.getString(2).getBytes(java.nio.charset.StandardCharsets.UTF_8),password(password.toCharArray(),Base64.decode(c.getString(1),0)).getBytes(java.nio.charset.StandardCharsets.UTF_8))){long id=c.getLong(0);prefs.edit().putLong("owner",id).remove("login_attempts").remove("login_locked").apply();return id;}
  }
  int count=prefs.getInt("login_attempts",0)+1;prefs.edit().putInt("login_attempts",count).putLong("login_locked",count>=5?System.currentTimeMillis()+60000:0).apply();throw new Exception("账号或密码不正确。");
 }
 public void profile(String name,String oldPassword,String newPassword)throws Exception{
  if(owner()==0)throw new Exception("请先登录。");JSONObject u=user(owner());
  ContentValues v=new ContentValues();v.put("name",name.trim().isEmpty()?u.optString("username"):name);
  if(!newPassword.isEmpty()){if(newPassword.length()<8)throw new Exception("新密码至少 8 位。");login(u.optString("username"),oldPassword);byte[] salt=new byte[24];new SecureRandom().nextBytes(salt);v.put("salt",Base64.encodeToString(salt,0));v.put("hash",password(newPassword.toCharArray(),salt));}
  getWritableDatabase().update("users",v,"id=?",new String[]{""+owner()});
 }
 public long save(String module,String title,String prompt,String original,JSONObject result){ContentValues v=new ContentValues();v.put("owner",owner());v.put("module",module);v.put("title",title);v.put("prompt",prompt);v.put("original",original);v.put("result",result.toString());v.put("date",new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm",java.util.Locale.CHINA).format(new java.util.Date()));return getWritableDatabase().insertOrThrow("records",null,v);}
 public void restoreRecord(JSONObject row)throws Exception{JSONObject result=row.optJSONObject("result");if(result==null)result=new JSONObject(row.optString("result","{}"));ContentValues v=new ContentValues();v.put("owner",owner());for(String key:new String[]{"module","title","prompt","original","date"})v.put(key,row.optString(key));v.put("result",result.toString());getWritableDatabase().insertOrThrow("records",null,v);}
 public JSONArray records(){JSONArray a=new JSONArray();try(Cursor c=getReadableDatabase().rawQuery("SELECT * FROM records WHERE owner=? ORDER BY id DESC",new String[]{""+owner()})){while(c.moveToNext())a.put(row(c));}return a;}
 public JSONArray questions()throws Exception{JSONArray a=new JSONArray(asset("questions.json"));try(Cursor c=getReadableDatabase().rawQuery("SELECT * FROM custom_questions ORDER BY id DESC",null)){while(c.moveToNext())a.put(row(c));}return a;}
 public void addQuestion(String module,String title,String prompt){ContentValues v=new ContentValues();v.put("module",module);v.put("title",title);v.put("prompt",prompt);getWritableDatabase().insertOrThrow("custom_questions",null,v);}
 public String asset(String name)throws Exception{try(java.io.InputStream in=context.getAssets().open(name)){return new String(AppIO.bytes(in,30_000_000),java.nio.charset.StandardCharsets.UTF_8);}}
 public String draft(String key){return prefs.getString("draft_"+owner()+"_"+key,"");}
 public void draft(String key,String text){prefs.edit().putString("draft_"+owner()+"_"+key,text).apply();}
}
