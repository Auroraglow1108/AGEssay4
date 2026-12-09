package com.ageessay4.mobile;
import android.content.Context;
import android.graphics.*;
import android.graphics.pdf.PdfDocument;
import android.text.*;
import android.text.style.MetricAffectingSpan;
import org.json.*;
import java.io.*;
import java.util.regex.*;

public final class ReportPdf implements Closeable {
 final PdfDocument document=new PdfDocument();final Typeface regular,bold;PdfDocument.Page page;Canvas canvas;int pageNumber;float y;static final int WIDTH=595,HEIGHT=842,MARGIN=36;
 ReportPdf(Context c){regular=Typeface.createFromAsset(c.getAssets(),"fonts/SourceSerif4-Regular.ttf");bold=Typeface.createFromAsset(c.getAssets(),"fonts/SourceSerif4-Semibold.ttf");newPage();}
 void newPage(){if(page!=null)finishPage();page=document.startPage(new PdfDocument.PageInfo.Builder(WIDTH,HEIGHT,++pageNumber).create());canvas=page.getCanvas();canvas.drawColor(Color.WHITE);y=MARGIN;}
 void finishPage(){Paint paint=new Paint(3);paint.setColor(0xff777777);paint.setTextSize(8);canvas.drawText("AGEssay4 · CET-4 practice",MARGIN,HEIGHT-20,paint);canvas.drawText(""+pageNumber,WIDTH-MARGIN-10,HEIGHT-20,paint);document.finishPage(page);}
 static final class Font extends MetricAffectingSpan{final Typeface face;Font(Typeface f){face=f;}public void updateMeasureState(TextPaint p){p.setTypeface(face);}public void updateDrawState(TextPaint p){p.setTypeface(face);}}
 void text(String value,boolean heading,int size){if(value==null||value.trim().isEmpty())return;TextPaint paint=new TextPaint(3);paint.setTextSize(size);paint.setColor(heading?Color.BLACK:0xff252525);paint.setTypeface(Typeface.create("sans-serif",heading?Typeface.BOLD:Typeface.NORMAL));SpannableString styled=new SpannableString(value);Matcher m=Pattern.compile("[\\x20-\\x7e]+").matcher(value);while(m.find())styled.setSpan(new Font(heading?bold:regular),m.start(),m.end(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);StaticLayout layout=StaticLayout.Builder.obtain(styled,0,styled.length(),paint,WIDTH-2*MARGIN).setIncludePad(false).setLineSpacing(2,1).build();int line=0;while(line<layout.getLineCount()){if(HEIGHT-36-y<22)newPage();int end=line;float available=HEIGHT-36-y;int startTop=layout.getLineTop(line);while(end<layout.getLineCount()&&layout.getLineBottom(end)-startTop<=available)end++;if(end==line){newPage();continue;}canvas.save();canvas.clipRect(MARGIN,y,WIDTH-MARGIN,y+layout.getLineBottom(end-1)-startTop);canvas.translate(MARGIN,y-startTop);layout.draw(canvas);canvas.restore();y+=layout.getLineBottom(end-1)-startTop;line=end;if(line<layout.getLineCount())newPage();}y+=heading?5:7;}
 static String describe(Object value){if(value==null||value==JSONObject.NULL)return "";if(value instanceof JSONObject){JSONObject v=(JSONObject)value;String original=v.optString("original",v.optString("word")),correction=v.optString("correction"),reason=v.optString("reason",v.optString("action"));return (!original.isEmpty()?original+(!correction.isEmpty()?" → "+correction:"")+"\n":"")+reason;}return value.toString();}
 static String array(JSONArray values){if(values==null||values.length()==0)return "本次未报告此类问题。";StringBuilder out=new StringBuilder();for(int i=0;i<values.length();i++)out.append(i+1).append(". ").append(describe(values.opt(i))).append('\n');return out.toString().trim();}
 void section(String name,String value){if(y>HEIGHT-70)newPage();text(name,true,12);text(value,false,11);}
 public static File export(Context c,JSONObject record)throws Exception{
  JSONObject r=record.optJSONObject("result");if(r==null)r=new JSONObject(record.optString("result","{}"));File folder=new File(c.getCacheDir(),"shared");folder.mkdirs();File file=new File(folder,"AGEssay4-report-"+System.currentTimeMillis()+".pdf");
  try(ReportPdf report=new ReportPdf(c)){report.text("AGEssay4  批改报告",true,21);report.text(record.optString("module")+" · "+record.optString("title")+"\n"+record.optString("date"),false,10);report.text("得分  "+r.optInt("score")+" / 15",true,18);report.text("学习参考，非官方考试成绩。"+r.optString("engine"),false,9);report.section("评分依据",r.optString("score_reason")+"\n"+r.optString("strength_note")+"\n"+r.optString("spelling_policy_note"));report.section("原题",record.optString("prompt"));report.section("原文",record.optString("original"));report.section("针对性评语",r.optString("review")+"\n"+r.optString("task_review")+"\n"+r.optString("language_review"));if(r.has("accuracy"))report.section("译文准确度",r.optString("accuracy"));String[] keys={"strengths","spelling","grammar","content","expression","omissions","mistranslations","additions","suggestions","next_steps"},titles={"优点","拼写问题","语法修正","内容问题","表达改进","漏译","错译","增译","优先修改建议","下一步训练"};for(int i=0;i<keys.length;i++)if(r.has(keys[i]))report.section(titles[i],array(r.optJSONArray(keys[i])));report.section("完整修改稿",r.optString("rewrite"));report.section("参考与边界","基于教育考试院大纲与可追溯教学案例。参考范文不是唯一标准答案。弱模式调整属于软件练习设置，不能等同真实考试人工评分。");report.finishPage();report.page=null;try(OutputStream out=new FileOutputStream(file)){report.document.writeTo(out);}}return file;
 }
 public void close(){document.close();}
}
