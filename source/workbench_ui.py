"""A single scrolling report and an animated, non-percentage waiting state."""
import html,time
from PySide6.QtCore import Qt,QTimer,QRectF
from PySide6.QtGui import QPainter,QPen,QColor,QFont
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QScrollArea,QStackedWidget,QFrame

class BusyIndicator(QWidget):
 def __init__(self,parent=None):
  super().__init__(parent);self.angle=0;self.setFixedSize(46,46);self.timer=QTimer(self);self.timer.setInterval(30);self.timer.timeout.connect(self.tick)
 def tick(self):self.angle=(self.angle+5)%360;self.update()
 def showEvent(self,event):self.timer.start();super().showEvent(event)
 def hideEvent(self,event):self.timer.stop();super().hideEvent(event)
 def paintEvent(self,event):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);r=QRectF(9,9,28,28);p.setPen(QPen(QColor('#818894'),2,Qt.SolidLine,Qt.RoundCap));p.drawArc(r,0,360*16);p.setPen(QPen(self.palette().windowText().color(),2.8,Qt.SolidLine,Qt.RoundCap));p.drawArc(r,int(-self.angle*16),95*16)

class Workbench(QWidget):
 def __init__(self,host):
  super().__init__();self.host=host;self.practice=None;self.record=None;self.started=0
  box=QVBoxLayout(self);box.setContentsMargins(34,27,34,25);box.setSpacing(18)
  row=QHBoxLayout();self.back=QPushButton('← 返回作答');self.back.clicked.connect(self.go_back);row.addWidget(self.back);row.addStretch();self.stop=QPushButton('停止批改');self.stop.setEnabled(False);self.stop.clicked.connect(lambda:self.practice.cancel_task() if self.practice else None);row.addWidget(self.stop);self.pdf=QPushButton('导出 PDF 报告');self.pdf.setObjectName('primary');self.pdf.clicked.connect(self.export);self.pdf.setEnabled(False);row.addWidget(self.pdf);box.addLayout(row)
  title=QLabel('批改报告');title.setObjectName('heading');box.addWidget(title)
  self.deck=QStackedWidget();box.addWidget(self.deck,1)
  waiting=QWidget();wl=QVBoxLayout(waiting);wl.addStretch();self.spinner=BusyIndicator();wl.addWidget(self.spinner,0,Qt.AlignHCenter)
  self.wait_title=QLabel('正在阅读你的作答');self.wait_title.setObjectName('heading');self.wait_title.setAlignment(Qt.AlignCenter);wl.addWidget(self.wait_title)
  self.stage=QLabel('先核对评分原则，再逐项批改。');self.stage.setWordWrap(True);self.stage.setAlignment(Qt.AlignCenter);self.stage.setObjectName('muted');wl.addWidget(self.stage)
  self.elapsed=QLabel();self.elapsed.setObjectName('muted');self.elapsed.setAlignment(Qt.AlignCenter);wl.addWidget(self.elapsed);wl.addStretch();self.deck.addWidget(waiting)
  self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.deck.addWidget(self.scroll);self.timer=QTimer(self);self.timer.timeout.connect(self.update_elapsed)
 def loading(self,practice,payload):
  self.practice=practice;self.record=None;self.stop.setEnabled(True);self.pdf.setEnabled(False);self.wait_title.setText('正在阅读你的'+('译文' if practice.module=='翻译' else '作文'));self.stage.setText('正在连接 AI，先核对评分知识库。');self.started=time.monotonic();self.timer.start(1000);self.update_elapsed();self.deck.setCurrentIndex(0);self.spinner.show()
 def update_elapsed(self):self.elapsed.setText('已等待 '+str(int(time.monotonic()-self.started))+' 秒 · 可返回查看原文，批改在后台继续')
 def progress(self,message):self.stage.setText(message)
 def cancelled(self):
  self.timer.stop();self.spinner.hide();self.stop.setEnabled(False);self.pdf.setEnabled(False);self.wait_title.setText('已停止批改');self.stage.setText('原文已保留，取消的结果不会保存。');self.elapsed.setText('返回作答后可重新提交。')
 def failed(self,message):
  self.timer.stop();self.spinner.hide();self.stop.setEnabled(False);self.wait_title.setText('本次批改未完成');self.stage.setText(message);self.elapsed.setText('原文已保留。返回作答后可重试，不会生成假分数。')
 def go_back(self):
  if self.practice:self.host.navigate(1 if self.practice.module=='作文' else 2)
 def export(self):
  if self.record:self.host.export_pdf_record(self.record)
 def clear(self):
  self.record=None;self.practice=None;self.stop.setEnabled(False);self.pdf.setEnabled(False);self.timer.stop();self.spinner.hide();old=self.scroll.takeWidget()
  if old:old.deleteLater()
  self.deck.setCurrentIndex(0);self.wait_title.setText("请先提交作答");self.stage.clear();self.elapsed.clear()
 def show_report(self,record,reference=''):
  self.timer.stop();self.spinner.hide();self.stop.setEnabled(False);self.record=record;self.pdf.setEnabled(True)
  import json
  result=record.get('result',{});result=json.loads(result) if isinstance(result,str) else result
  panel=QWidget();body=QVBoxLayout(panel);body.setContentsMargins(0,0,12,16);body.setSpacing(16)
  def card(title,text):
   f=QFrame();f.setObjectName('card');layout=QVBoxLayout(f);layout.setContentsMargins(24,20,24,20);heading=QLabel(title);heading.setFont(QFont('Microsoft YaHei UI',14,QFont.Bold));layout.addWidget(heading)
   q=QLabel(str(text or '未报告'));q.setTextFormat(Qt.PlainText);q.setWordWrap(True);q.setTextInteractionFlags(Qt.TextSelectableByMouse);q.setStyleSheet('font-size:18px;');layout.addWidget(q);body.addWidget(f);return layout
  score=result.get('score');card(('未评分' if score is None else f'{score:g} / 15')+'  ·  '+result.get('band',''),record.get('title','')+'\n'+result.get('engine',''))
  card('01  评语与具体分数依据',result.get('review','')+'\n\n'+result.get('score_reason',''))
  for key,title in [('accuracy','译文准确度'),('task_review','任务与内容'),('language_review','语言与衔接'),('strengths','值得保留'),('next_steps','优先改进')]:
   if result.get(key):card(title,'\n'.join(str(x) for x in result[key]) if isinstance(result[key],list) else result[key])
  error_parts=[]
  for key,title in [('grammar','语法'),('spelling','拼写'),('content','内容'),('expression','表达'),('omissions','漏译'),('mistranslations','错译'),('additions','增译'),('suggestions','修改建议')]:
   items=result.get(key,[])
   if not items:continue
   lines=[]
   for item in items:
    if isinstance(item,dict):
     labels={'original':'原文','correction':'修改','reason':'说明','action':'建议','suggestion':'建议','priority':'优先级'};lines.append('\n'.join(labels.get(k,k)+'：'+str(v) for k,v in item.items()))
    else:lines.append(str(item))
   error_parts.append(title+'\n'+'\n\n'.join(lines))
  card('02  纠错与修改建议','\n\n'.join(error_parts) or '本次未报告具体错误，仍请人工复核。')
  card('03  完整修改稿',result.get('rewrite',''));card('04  原题与原文',record.get('prompt','')+'\n\n'+record.get('original',''))
  if reference:card('05  参考内容',reference)
  if result.get('evidence_note'):card('引用复核',result['evidence_note'])
  body.addStretch();old=self.scroll.takeWidget()
  if old:old.deleteLater()
  self.scroll.setWidget(panel);self.deck.setCurrentIndex(1);self.scroll.verticalScrollBar().setValue(0)
