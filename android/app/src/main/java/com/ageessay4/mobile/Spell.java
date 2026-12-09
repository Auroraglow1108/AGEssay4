package com.ageessay4.mobile;
import android.content.Context;
import java.io.*;
import java.util.*;
import java.util.regex.*;
import org.json.*;

public final class Spell {
 private static volatile Set<String> words;
 static Set<String> dictionary(Context c)throws Exception{if(words==null)synchronized(Spell.class){if(words==null){Set<String> d=new HashSet<>();try(BufferedReader r=new BufferedReader(new InputStreamReader(c.getAssets().open("dictionary.txt")))){String line;while((line=r.readLine())!=null)d.add(line.split(" ",2)[0].toLowerCase(Locale.ROOT));}words=d;}}return words;}
 public static JSONArray check(Context c,String text)throws Exception{Set<String> d=dictionary(c);JSONArray out=new JSONArray();Matcher m=Pattern.compile("[A-Za-z]+(?:'[A-Za-z]+)?").matcher(text);Set<String> seen=new HashSet<>();while(m.find()){if(Thread.interrupted())throw new InterruptedException();String token=m.group(),lower=token.toLowerCase(Locale.ROOT);if(d.contains(lower)||lower.length()<2||lower.contains("'")||!seen.add(lower))continue;LinkedHashSet<String> candidates=new LinkedHashSet<>();for(int i=0;i<lower.length();i++){String deleted=lower.substring(0,i)+lower.substring(i+1);if(d.contains(deleted))candidates.add(deleted);if(i+1<lower.length()){String swapped=lower.substring(0,i)+lower.charAt(i+1)+lower.charAt(i)+lower.substring(i+2);if(d.contains(swapped))candidates.add(swapped);}for(char a='a';a<='z';a++){String changed=lower.substring(0,i)+a+lower.substring(i+1);if(d.contains(changed))candidates.add(changed);}}for(int i=0;i<=lower.length();i++)for(char a='a';a<='z';a++){String added=lower.substring(0,i)+a+lower.substring(i);if(d.contains(added))candidates.add(added);}JSONArray options=new JSONArray();for(String candidate:candidates){if(options.length()==6)break;options.put(candidate);}out.put(new JSONObject().put("word",token).put("suggestions",options).put("start",m.start()).put("end",m.end()));}return out;}
}
