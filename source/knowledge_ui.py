import html
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
import core,scoring_knowledge
class KnowledgeDialog(QDialog):
 def __init__(self,parent):
  super().__init__(parent);self.setWindowTitle('AGEssay4 · 评分知识库');self.resize(1100,760);box=QVBoxLayout(self);title=QLabel('有依据的具体评分');title.setObjectName('heading');box.addWidget(title);box.addWidget(QLabel('公开教学评分例，非正式考试成绩认证。逐分解释由 AGEssay4 整理，官方采用整体评分。'))
  self.tabs=QTabWidget();box.addWidget(self.tabs,1);rules=QTextBrowser();rules.setPlainText(scoring_knowledge.calibration('作文').split('可靠公开教学评分例')[0]);self.tabs.addTab(rules,'0–15 分与评分原则')
  body=QWidget();layout=QHBoxLayout(body);self.list=QListWidget();self.list.setMaximumWidth(300);self.view=QTextBrowser();self.view.setOpenExternalLinks(True);layout.addWidget(self.list);layout.addWidget(self.view,1);self.tabs.addTab(body,'真实教学评分实例')
  self.samples=scoring_knowledge.load()['samples']
  for sample in self.samples:self.list.addItem(f"{sample['score']} 分  ·  {sample['title']}\n{sample['publisher']}")
  self.list.currentRowChanged.connect(self.display);self.list.setCurrentRow(0)
  sources=QTextBrowser();sources.setOpenExternalLinks(True);sources.setHtml('<br/>'.join('<p>'+html.escape(s['title'])+'<br/>'+html.escape(s['authority'])+'<br/><a href="'+html.escape(s['url'])+'">查看原始发布网站</a></p>' for s in scoring_knowledge.load()['sources']));self.tabs.addTab(sources,'来源与可靠性')
  row=QHBoxLayout();original=QPushButton('打开所选实例原始资料');original.clicked.connect(self.original);row.addWidget(original);row.addStretch();close=QPushButton('关闭');close.clicked.connect(self.accept);row.addWidget(close);box.addLayout(row)
 def display(self,row):
  if not 0<=row<len(self.samples):return
  s=self.samples[row];text='<h2>'+str(s['score'])+' / 15</h2><p>'+html.escape(s['kind'])+'</p>'
  if s.get('essay'):text+='<h3>原稿</h3><p>'+html.escape(s['essay']).replace('\n','<br/>')+'</p>'
  if s.get('image'):
   url=QUrl.fromLocalFile(str(core.RESOURCE/'assets/knowledge'/s['image'])).toString();text+='<p><img src="'+url+'" width="680"/></p>'
  text+='<h3>发布者点评</h3><p>'+html.escape(s['comment']).replace('\n','<br/>')+'</p><p><a href="'+html.escape(s['source_url'])+'">原始来源</a></p>';self.view.setHtml(text)
 def original(self):
  row=self.list.currentRow()
  if row>=0:QDesktopServices.openUrl(QUrl.fromLocalFile(str(core.RESOURCE/'assets/knowledge'/self.samples[row]['source_file'])))
