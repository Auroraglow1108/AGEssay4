package com.ageessay4.mobile;
import org.json.*;
import java.net.URI;
import java.util.regex.*;

public final class Policy {
 public static int words(String text){Matcher m=Pattern.compile("[A-Za-z]+(?:'[A-Za-z]+)?").matcher(text);int n=0;while(m.find())n++;return n;}
 public static String endpoint(String root)throws Exception{URI u=new URI(root.trim());if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null)throw new Exception("请输入不含密钥的 HTTPS 服务地址。");String s=root.trim().replaceAll("/+$","");if(s.endsWith("/chat/completions"))return s;return s+(u.getPath().isEmpty()&&!u.getHost().equals("api.deepseek.com")?"/v1/chat/completions":"/chat/completions");}
 public static JSONObject parse(String raw)throws Exception{raw=raw.replaceAll("(?s)<think>.*?</think>","").trim().replaceAll("^```(?:json)?\\s*|\\s*```$","");int start=raw.indexOf('{'),end=raw.lastIndexOf('}');if(start<0||end<start)throw new Exception("AI 结果不完整，未保存分数。");return new JSONObject(raw.substring(start,end+1));}
 public static int integer(JSONObject o,String key,int min,int max)throws Exception{Object value=o.opt(key);if(!(value instanceof Number)||((Number)value).doubleValue()!=((Number)value).intValue())throw new Exception("AI 未返回有效整数分数："+key);int n=((Number)value).intValue();if(n<min||n>max)throw new Exception("AI 分数超出范围。");return n;}
 public static JSONObject apply(JSONObject r,JSONObject p)throws Exception{
  int score=integer(r,"score",0,15);if(r.optString("review").trim().isEmpty()||r.optString("rewrite").trim().isEmpty())throw new Exception("AI 结果缺少评语或修改稿，未保存分数。");
  if(p.optString("module").equals("翻译")&&r.optString("accuracy").trim().isEmpty())throw new Exception("译文准确度缺失，未保存分数。");
  for(String field:new String[]{"spelling","grammar","content","expression","suggestions","omissions","mistranslations","additions"})if(!(r.opt(field) instanceof JSONArray))throw new Exception("AI 结果缺少模块："+field);
  if(p.optBoolean("ignore_spelling")){
   JSONObject s=r.optJSONObject("spelling_assessment");if(s==null)throw new Exception("AI 缺少拼写分项，未保存分数。");int base=integer(s,"non_spelling_score",0,15);Object d=s.opt("ordinary_spelling_deduction");if(!(d instanceof Number)||s.optDouble("ordinary_spelling_deduction",-1)<0||s.optDouble("ordinary_spelling_deduction",-1)>base)throw new Exception("拼写分项不合理，未保存分数。");double deduction=s.getDouble("ordinary_spelling_deduction");score=(int)Math.floor(base-.15*deduction+.5);r.put("spelling_impact_factor",.15).put("spelling_policy_note","拼写问题完整保留；普通拼写扣分 "+deduction+" × 15%。10 处按 1.5 处等效影响考虑，不等于扣 1.5 分。");
  }
  int adjustment=0;String strength=p.optString("grading_strength","strong");if(!strength.equals("strong")&&!strength.equals("weak"))throw new Exception("未知批改强度。");
  if(strength.equals("weak")){JSONObject a=r.optJSONObject("weak_assessment");if(a==null||a.optString("reason").trim().isEmpty())throw new Exception("AI 缺少弱模式依据，未保存分数。");adjustment=integer(a,"adjustment",0,2);if(score==0)adjustment=0;adjustment=Math.min(adjustment,15-score);}
  r.put("strict_score",score).put("weak_adjustment",adjustment).put("grading_strength",strength).put("score",score+adjustment).put("strength_note","批改强度："+(strength.equals("weak")?"弱":"强")+"。基础分 "+score+"，调整 +"+adjustment+"，最终 "+(score+adjustment)+"/15。"+(strength.equals("weak")?r.getJSONObject("weak_assessment").getString("reason"):"保留原有标准。")+"此为练习设置，非官方宽严档。");
  for(String field:new String[]{"grammar","expression","content","omissions","mistranslations","additions"}){JSONArray a=r.optJSONArray(field),filtered=new JSONArray();for(int i=0;i<a.length();i++){Object item=a.get(i);if(item instanceof JSONObject){String original=((JSONObject)item).optString("original");if(!original.trim().isEmpty()&&!p.optString("text").contains(original))continue;}filtered.put(item);}r.put(field,filtered);}
  return r;
 }
}
