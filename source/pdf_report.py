"""Portable, embedded-font A4 reports with conservative pagination."""
from pathlib import Path
import json,re,html,datetime,os
def fonts():
 from reportlab.pdfbase import pdfmetrics
 from reportlab.pdfbase.ttfonts import TTFont
 import core
 if 'AGChinese' not in pdfmetrics.getRegisteredFontNames():
  windows=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
  choices=[windows/'msyh.ttc',windows/'simsun.ttc',core.RESOURCE/'assets/fonts/cjk.ttf']
  path=next((p for p in choices if p.exists()),None)
  if not path:raise ValueError('中文字体未找到，无法安全导出 PDF。')
  pdfmetrics.registerFont(TTFont('AGChinese',str(path),subfontIndex=0))
  regular=core.RESOURCE/'assets/fonts/SourceSerif4-Regular.ttf';bold=core.RESOURCE/'assets/fonts/SourceSerif4-Semibold.ttf'
  bold_cn=windows/'msyhbd.ttc'
  pdfmetrics.registerFont(TTFont('AGChineseBold',str(bold_cn if bold_cn.exists() else path),subfontIndex=0))
  pdfmetrics.registerFont(TTFont('AGEnglish',str(regular if regular.exists() else path)))
  pdfmetrics.registerFont(TTFont('AGBold',str(bold if bold.exists() else path)))
 return 'AGChinese','AGEnglish','AGBold','AGChineseBold'
def export(record,path,profile=None):
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether,HRFlowable,PageBreak
 from reportlab.lib.styles import ParagraphStyle
 from reportlab.lib import colors
 from reportlab.lib.pagesizes import A4
 cn,en,bold,cnb=fonts();profile=profile or {};result=record.get('result',{})
 if isinstance(result,str):result=json.loads(result)
 def markup(text,strong=False):
  text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(text or ''))
  output=[]
  for piece in re.split(r'([\x20-\x7e\u00a0-\u024f\u2000-\u206f]+)',text):
   safe=html.escape(piece).replace('\n','<br/>')
   font=(bold if strong else en) if piece and all(32<=ord(c)<=126 or 0xa0<=ord(c)<=0x24f or 0x2000<=ord(c)<=0x206f for c in piece) else (cnb if strong else cn)
   output.append('<font name="'+font+'">'+safe+'</font>')
  return ''.join(output)
 body=ParagraphStyle('body',fontName=cn,fontSize=10.5,leading=14.5,textColor=colors.HexColor('#242930'),spaceAfter=5,wordWrap='CJK')
 heading=ParagraphStyle('heading',parent=body,fontName=cnb,fontSize=11.5,leading=16,spaceBefore=9,spaceAfter=4,keepWithNext=True)
 small=ParagraphStyle('small',parent=body,fontSize=8,leading=10.5,textColor=colors.HexColor('#69717c'))
 story=[]
 def paragraph(text,style=body):return Paragraph(markup(text,style.fontName in [cnb,bold]),style)
 def section(title,text):
  story.append(paragraph(title,heading));story.append(paragraph(text or '未提供',body))
 title=ParagraphStyle('title',parent=body,fontName=bold,fontSize=23,leading=27)
 story+=[Paragraph('AGEssay4',title),paragraph('CET-4  /  '+record.get('module','作文')+'批改报告',small),Spacer(1,7)]
 score=result.get('score',record.get('score'));scoretext='未评分' if score is None else f'{score:g} / 15'
 info=[paragraph('得分  '+scoretext,heading),paragraph('练习者  '+profile.get('display_name','未登录练习')+'\n日期  '+str(record.get('date',datetime.datetime.now().isoformat(timespec='seconds'))).replace('T',' '),small)]
 table=Table([info],colWidths=[175,336]);table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#f2f4f6')),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#dce1e7')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),14),('RIGHTPADDING',(0,0),(-1,-1),14),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),10)]));story.append(table)
 story.append(paragraph(result.get('band','')+'  ·  '+result.get('engine','尚未使用 AI 评分'),small))
 if result.get('knowledge_check'):story.append(paragraph('评分前已核对知识库总体评分原则；资料来源见报告末尾。',small))
 section('01  原题',record.get('title','')+'\n'+record.get('prompt',''))
 section('02  原文',record.get('original',''))
 section('03  点评与评分依据',result.get('review','未评分练习。'))
 for key,title in [('score_reason','具体分数依据'),('task_review','任务与内容'),('language_review','语言与连贯'),('accuracy','译文准确度'),('evidence_note','引用复核提示')]:
  if result.get(key):story.append(paragraph(title,heading));story.append(paragraph(str(result[key])))
 for key,title in [('strengths','值得保留'),('next_steps','优先改进')]:
  if result.get(key):story.append(paragraph(title,heading));story.append(paragraph('\n'.join(str(x) for x in result[key])))
 story.append(paragraph('04  语法修正与其他问题',heading))
 for key,title in [('grammar','语法'),('spelling','拼写'),('content','内容'),('expression','表达'),('omissions','漏译'),('mistranslations','错译'),('additions','增译'),('suggestions','修改建议')]:
  items=result.get(key,[])
  if not items:continue
  story.append(paragraph(title,heading))
  for i,item in enumerate(items,1):
   if isinstance(item,dict):
    original=item.get('original',item.get('before',''));correction=item.get('correction',item.get('replacement',item.get('after','')))
    action=item.get('action',item.get('suggestion',item.get('advice',item.get('message',''))));reason=item.get('reason',item.get('explanation',''))
    lines=[]
    if original:lines.append(f'{i}. 原文：'+str(original))
    if correction:lines.append('修改：'+str(correction))
    if action:lines.append((f'{i}. ' if not lines else '建议：')+str(action))
    if reason:lines.append('说明：'+str(reason))
    if not lines:lines=[f'{i}. '+'；'.join(str(v) for k,v in item.items() if k!='priority')]
   else:lines=[f'{i}. '+str(item)]
   story.append(paragraph('\n'.join(lines)));story.append(HRFlowable(width='100%',thickness=.35,color=colors.HexColor('#e2e6eb')));story.append(Spacer(1,4))
 if not any(result.get(k) for k in ['grammar','spelling','content','expression','omissions','mistranslations','additions','suggestions']):story.append(paragraph('本次结果未报告具体问题；这不代表没有错误。',small))
 section('05  完整修改稿',result.get('rewrite','未生成修改稿。'))
 if result.get('scoring_sources'):
  story.append(paragraph('评分资料来源',heading))
  for source in result['scoring_sources']:
   safe_url=html.escape(source['url'],quote=True);story.append(Paragraph('<link href="'+safe_url+'" color="#555d69">'+markup(source['title'])+'</link>',small))
 story.append(paragraph('AI 辅助练习报告，分数为 15 分制原始练习分，非官方考试成绩。请结合原题和人工复核判断。',small))
 # Balance short two-page reports at a section boundary rather than leaving a tiny final page.
 measured=[];total=0
 for item in story:
  height=item.wrap(511,10000)[1]+getattr(item,'getSpaceBefore',lambda:0)()+getattr(item,'getSpaceAfter',lambda:0)();measured.append(total);total+=height
 if 750<total<1400:
  candidates=[i for i,item in enumerate(story) if isinstance(item,Paragraph) and item.style.name=='heading' and measured[i]>total*.35 and measured[i]<total*.65]
  primary=[i for i in candidates if re.match(r'0[1-5] ',story[i].getPlainText())]
  if primary:candidates=primary
  if candidates:
   split=min(candidates,key=lambda i:abs(measured[i]-total/2));story.insert(split,PageBreak())
 destination=Path(path)
 if destination.suffix.lower()!='.pdf':destination=destination.with_suffix('.pdf')
 destination.parent.mkdir(parents=True,exist_ok=True);temporary=destination.with_name(destination.name+'.tmp')
 def footer(canvas,doc):
  canvas.setStrokeColor(colors.HexColor('#dfe4ea'));canvas.line(36,35,A4[0]-36,35);canvas.setFont(en,8);canvas.setFillColor(colors.HexColor('#747d89'));canvas.drawString(36,22,'AGEssay4  |  Practice Review');canvas.drawRightString(A4[0]-36,22,str(doc.page))
 try:
  SimpleDocTemplate(str(temporary),pagesize=A4,rightMargin=36,leftMargin=36,topMargin=32,bottomMargin=48,title='AGEssay4 - '+record.get('title','Practice Report'),author='AGEssay4',allowSplitting=1).build(story,onFirstPage=footer,onLaterPages=footer)
  temporary.replace(destination)
 except Exception:
  temporary.unlink(missing_ok=True);raise
 return str(destination)
