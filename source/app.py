import sys,json,traceback,datetime,html,re,difflib
from pathlib import Path
from PySide6.QtCore import Qt,Signal,QObject,QRunnable,QThreadPool,QTimer,QUrl,QSize
from PySide6.QtGui import QIcon,QFont,QPainter,QPen,QColor,QDesktopServices,QPixmap,QTextCursor,QTextCharFormat
from PySide6.QtWidgets import *
import core
from workbench_ui import Workbench,BusyIndicator
from task_process import ProcessJob
from ui_adaptation import FlowLayout
APP=None
STYLE='''
QWidget{background:#101113;color:#f4f4f5;font-family:"Trebuchet MS","Microsoft YaHei UI";font-size:17px;}
QMainWindow{background:#101113;} QLabel{background:transparent;} QFrame#sidebar{background:#0b0c0e;border-right:1px solid #24262b;}
QLabel#muted{color:#979ba5;} QLabel#heading{font-size:27px;font-weight:600;} QLabel#hero{font-size:35px;font-weight:600;}
QLabel#number{font-size:32px;font-weight:600;} QFrame#card{background:#181a1e;border:1px solid #2a2d33;border-radius:12px;}
QFrame#card QLabel{background:transparent;} QPushButton{background:#202227;border:1px solid #35383f;border-radius:8px;padding:12px 18px;min-height:26px;font-size:17px;}
QPushButton:hover{background:#2c2f35;border-color:#676b75;} QPushButton:pressed{background:#383b43;} QPushButton:disabled{color:#666b75;background:#1b1d21;border-color:#25272c;}
QPushButton#primary{background:#f0f0f2;color:#101113;border:1px solid #f0f0f2;font-weight:600;} QPushButton#primary:hover{background:#fff;}
QPushButton#nav{background:transparent;border:0;text-align:left;color:#999ea8;padding:13px 16px;} QPushButton#nav:checked{background:#24262b;color:white;} QPushButton#nav:hover{background:#1b1d22;}
QLineEdit,QPlainTextEdit,QTextEdit,QComboBox{background:#15171b;border:1px solid #33363d;border-radius:7px;padding:9px;selection-background-color:#4a4e58;}
QPlainTextEdit,QTextEdit{font-size:19px;line-height:1.5;} QPlainTextEdit#englishEdit{font-family:"Georgia","Microsoft YaHei UI";font-size:18px;}
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus{border-color:#9096a1;} QComboBox QAbstractItemView{background:#202227;selection-background-color:#363a43;}
QTabWidget::pane{border:1px solid #30333a;border-radius:8px;} QTabBar::tab{padding:10px 19px;background:#15171b;color:#a9adb6;} QTabBar::tab:selected{background:#292c33;color:white;}
QTableWidget{background:#15171b;border:1px solid #30333a;gridline-color:#262930;selection-background-color:#343842;alternate-background-color:#1b1e23;}
QHeaderView::section{background:#24272e;padding:10px;border:0;color:#b3b8c3;} QScrollArea{border:0;} QScrollBar:vertical{background:#14161a;width:9px;} QScrollBar::handle:vertical{background:#454a54;border-radius:4px;min-height:25px;} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QProgressBar{border:0;background:#23262d;border-radius:3px;height:5px;} QProgressBar::chunk{background:#c1c6d0;} QToolTip{background:#2c3039;color:white;border:1px solid #666;padding:6px;}
'''
def label(text,kind=None):
 w=QLabel(text);w.setWordWrap(True)
 if kind:w.setObjectName(kind)
 return w
def button(text,fn,primary=False):
 w=QPushButton(text);w.clicked.connect(fn)
 if primary:w.setObjectName('primary')
 return w
def card():
 f=QFrame();f.setObjectName('card');l=QVBoxLayout(f);l.setContentsMargins(22,20,22,20);l.setSpacing(13);return f,l
def textview(text=''):
 w=QTextEdit();w.setReadOnly(True);w.setPlainText(text);return w

def changed_spans(original,current):
 old=list(re.finditer(r"\w+|[^\w\s]",original));new=list(re.finditer(r"\w+|[^\w\s]",current))
 matcher=difflib.SequenceMatcher(None,[m.group() for m in old],[m.group() for m in new],autojunk=False)
 return [(new[j1].start(),new[j2-1].end()) for tag,i1,i2,j1,j2 in matcher.get_opcodes() if tag!='equal' and j2>j1]
def diff_html(original,current):
 result='';pos=0
 for start,end in changed_spans(original,current):
  result+=html.escape(current[pos:start])+'<span style="color:#e34b55;font-weight:600">'+html.escape(current[start:end])+'</span>';pos=end
 return '<p>'+result+html.escape(current[pos:])+'</p>'
def change_selections(target,original):
 current=target.toPlainText();selections=[]
 for start,end in changed_spans(original,current):
  item=QTextEdit.ExtraSelection();cursor=target.textCursor();cursor.setPosition(len(current[:start].encode('utf-16-le'))//2);cursor.setPosition(len(current[:end].encode('utf-16-le'))//2,QTextCursor.KeepAnchor);item.cursor=cursor;item.format.setForeground(QColor('#e34b55'));item.format.setFontWeight(QFont.DemiBold);selections.append(item)
 return selections
def mark_changes(target,original):target.setExtraSelections(change_selections(target,original))

class OCRReview(QDialog):
 def __init__(self,report,parent=None):
  super().__init__(parent);self.report=report;self.setWindowTitle('识别校对 · 确认后才写入');self.resize(1050,700)
  layout=QVBoxLayout(self);layout.setContentsMargins(24,22,24,22);layout.setSpacing(14)
  layout.addWidget(label('逐行核对识别结果','heading'))
  layout.addWidget(label(f"{report.get('engine','PP-OCRv5')} · {report['uncertain_count']} 行待确认。下拉可选字形候选，也可直接修改；置信度不是正确率。题面专用识别保留原字词，不自动改写题目。",'muted'))
  self.diff=textview();self.diff.setMaximumHeight(110);layout.addWidget(self.diff)
  self.preview=QLabel('选择一行，查看对应照片局部');self.preview.setAlignment(Qt.AlignCenter);self.preview.setMinimumHeight(95);layout.addWidget(self.preview)
  self.table=QTableWidget(len(report['lines']),3);self.table.setHorizontalHeaderLabels(['位置 / 状态','识别文字 · 可选择或直接编辑','置信度']);self.table.verticalHeader().hide();self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.setColumnWidth(0,215);self.table.setColumnWidth(2,100);self.choices=[]
  for i,line in enumerate(report['lines']):
   self.table.setRowHeight(i,76);self.table.setItem(i,0,QTableWidgetItem(f"第 {line['page']} 页 · {'待确认' if line['uncertain'] else '可读'}\n{line.get('reason','')}"));combo=QComboBox();combo.setEditable(True);combo.addItems(line['candidates']);self.table.setCellWidget(i,1,combo);self.choices.append(combo);combo.currentTextChanged.connect(lambda _,row=i:self.show_diff(row));self.table.setItem(i,2,QTableWidgetItem(f"{line['confidence']:.1%}"))
  self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.currentCellChanged.connect(lambda row,*_:self.show_crop(row));layout.addWidget(self.table,1)
  controls=FlowLayout()
  self.ai_job=None;self.ai_button=button('AI 复核本行',self.ai_review);controls.addWidget(self.ai_button);self.ai_stop=button('停止 AI 复核',lambda:self.ai_job.cancel() if self.ai_job else None);self.ai_stop.setEnabled(False);controls.addWidget(self.ai_stop)
  if report.get('source_path'):controls.addWidget(button('打开完整原图',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(report['source_path']))))
  controls.addStretch();
  if report.get('language')=='en' and parent is not None and not report.get('is_prompt'):
   def deepen():self.reject();QTimer.singleShot(0,lambda:parent.recognize_photo(report['source_path'],parent.prompt if report.get('is_prompt') else parent.editor,'en_deep'))
   controls.addWidget(button('深度识别（较慢）',deepen))
  controls.addWidget(button('取消',self.reject));controls.addWidget(button('确认并写入',self.accept,True));layout.addLayout(controls)
  if report['lines']:self.table.setCurrentCell(0,0)
 def show_crop(self,row):
  if row<0:return
  self.show_diff(row)
  import base64
  pix=QPixmap();pix.loadFromData(base64.b64decode(self.report['lines'][row]['crop']));self.preview.setPixmap(pix.scaled(960,120,Qt.KeepAspectRatio,Qt.SmoothTransformation))
 def show_diff(self,row):
  if row!=self.table.currentRow():return
  line=self.report['lines'][row];chosen=self.choices[row].currentText();notes=line.get('candidate_notes',{});self.diff.setHtml('<p>'+html.escape(notes.get(chosen,'字形识别候选 / 手动修改'))+' · 红色为相对原始识别改动的内容</p>'+diff_html(line['original'],chosen))
 def texts(self):return [c.currentText() for c in self.choices]
 def ai_review(self):
  row=self.table.currentRow()
  if row<0:return
  cfg=core.config();vision=cfg.get('ai_mode')=='own_api' and cfg.get('api_vision_enabled',False)
  message=('将发送当前行的照片局部与相邻识别文字给你配置的 API。该模型须支持图片输入。' if vision else '将发送当前行及相邻识别文字给所选 AI；不会上传照片。它只能提供文字推测，无法核实字形。')+'\n\n结果只添加为候选，不自动替换原文。是否继续？'
  if QMessageBox.question(self,'AI 辅助识别',message)!=QMessageBox.Yes:return
  import ai_ocr
  self.ai_button.setEnabled(False);self.diff.setPlainText('AI 正在复核本行，免费版可能排队…')
  snapshot=json.loads(json.dumps(self.report));snapshot['lines'][row]['text']=self.choices[row].currentText()
  def finish(result):
   self.report=ai_ocr.add_candidate(self.report,row,result);combo=self.choices[row];old=combo.currentText()
   if combo.findText(result['text'])<0:combo.addItem(result['text'])
   combo.setCurrentText(old);self.table.item(row,0).setText('AI 候选待确认');self.diff.setHtml('<p>'+html.escape(result['reason'])+'</p>'+diff_html(old,result['text'])+'<p>下拉列表中选择 AI 候选后，确认并写入。</p>')
  self.ai_stop.setEnabled(True)
  def finished():self.ai_button.setEnabled(True);self.ai_stop.setEnabled(False);self.ai_job=None
  self.ai_job=self.parent().win.run(lambda:ai_ocr.review_line(cfg,snapshot,row),finish,finished,lambda error:self.diff.setPlainText(error),task_spec=('ai_review',(cfg,snapshot,row)),cancelled=lambda:self.diff.setPlainText('已停止 AI 复核，原文及候选未改变。'))
 def reject(self):
  if self.ai_job:self.ai_job.cancel()
  super().reject()
 def accept(self):
  if not self.ai_button.isEnabled():self.diff.setPlainText('AI 复核进行中，请等待请求完成。');return
  super().accept()
class Events(QObject):
 success=Signal(object);error=Signal(str);done=Signal();progress=Signal(str)
class Job(QRunnable):
 def __init__(self,fn,with_progress=False):super().__init__();self.fn=fn;self.with_progress=with_progress;self.events=Events()
 def run(self):
  try:self.events.success.emit(self.fn(self.events.progress.emit) if self.with_progress else self.fn())
  except Exception as e:self.events.error.emit(str(e));(core.DATA/'errors.log').open('a',encoding='utf-8').write(traceback.format_exc()+'\n')
  finally:self.events.done.emit()
class Page(QScrollArea):
 def __init__(self,title,subtitle):
  super().__init__();self.body=QWidget();self.setWidgetResizable(True);self.setWidget(self.body);self.setMinimumSize(0,0);self.box=QVBoxLayout(self.body);self.box.setContentsMargins(34,27,34,25);self.box.setSpacing(19)
  self.box.addWidget(label(title,'heading'));self.box.addWidget(label(subtitle,'muted'))
class Results(QTabWidget):
 def __init__(self):
  super().__init__();self.over=textview('完成批改后，在这里查看分数和评语。');self.errors=textview();self.rewrite=textview();self.ref=textview();self.addTab(self.over,'评分与评语');self.addTab(self.errors,'纠错与建议');self.addTab(self.rewrite,'修改稿');self.addTab(self.ref,'参考与标准')
 def clear_result(self):
  self.over.setPlainText('当前内容尚未批改。');self.errors.clear();self.rewrite.clear();self.setCurrentIndex(0)
 def show_result(self,r,reference=''):
  score=r.get('score');self.over.setPlainText(('尚未评分 · 已保存练习' if score is None else f"{score:g} / 15\n{r.get('band','')} · {r.get('engine','联网 AI')}")+ '\n\n'+r.get('review','')+('\n\n译文准确度：'+str(r['accuracy']) if 'accuracy'in r else ''))
  extra=''
  for key,title in [('score_reason','具体分数依据'),('task_review','任务与内容'),('language_review','语言与衔接'),('evidence_note','引用复核')]:
   if r.get(key):extra+='\n\n'+title+'\n'+str(r[key])
  for key,title in [('strengths','值得保留'),('next_steps','优先改进')]:
   if r.get(key):extra+='\n\n'+title+'\n'+'\n'.join(str(x) for x in r[key])
  self.over.setPlainText(self.over.toPlainText()+extra)
  keys=[('spelling','拼写'),('grammar','语法'),('content','内容'),('expression','表达'),('omissions','漏译'),('mistranslations','错译'),('additions','增译'),('suggestions','修改建议')]
  def fmt(x):return x if isinstance(x,str) else '\n'.join(str(k)+'：'+str(v) for k,v in x.items())
  self.errors.setPlainText('\n\n'.join(title+'\n'+('\n'.join('• '+fmt(x) for x in r.get(key,[])) or '未报告') for key,title in keys))
  self.rewrite.setPlainText(r.get('rewrite',''));self.ref.setPlainText(('以下参考文字由 OCR 辅助识别，可能有粘连、漏字或双栏混杂；请以“查看参考”中的清晰 PDF 原页为准。\n\n'+reference if reference else '本题参考文字未载入，请查看参考原页。')+'\n\n'+core.RUBRIC);self.setCurrentIndex(0)
class Practice(Page):
 def __init__(self,win,module):
  super().__init__(module+'练习', '从真题出发，逐步检查文字、拼写和表达。分数使用 15 分原始评分。')
  self.win=win;self.module=module;self.current={};self.spell_revision=None;self.revision=0;self.ignored=False;self.last_result=None;self.last_report=None;self.jobs=0;self.correction_baseline=None;self.active_job=None
  row=QHBoxLayout();self.choice=QComboBox();self.choice.setMinimumWidth(200);row.addWidget(self.choice,1);row.addWidget(button('自定义题目',self.custom));self.box.addLayout(row)
  self.choice.currentIndexChanged.connect(self.choose)
  splitter=QSplitter(Qt.Horizontal);self.box.addWidget(splitter,1)
  left,l=card();splitter.addWidget(left)
  l.addWidget(label('中文翻译题面' if module=='翻译' else '英文作文题面','muted'));self.prompt=QPlainTextEdit();self.prompt.setPlaceholderText('输入作文要求或待翻译的中文段落。扫描题面可点击“识别题面”。');self.prompt.setMaximumHeight(145);l.addWidget(self.prompt)
  r=FlowLayout();r.addWidget(button('查看题面',lambda:self.open_file('question_file')));r.addWidget(button('识别题面',self.read_prompt));r.addWidget(button('题目照片识别',self.upload_prompt));l.addLayout(r)
  l.addWidget(label('你的英文'+('作文' if module=='作文' else '译文'),'muted'));self.editor=QPlainTextEdit();self.editor.setObjectName('englishEdit');self.editor.setPlaceholderText('在这里输入或粘贴英文，也可以上传手写图片。\n\n图片识别后，请先检查文字，再进行拼写检查。');l.addWidget(self.editor,1)
  self.editor.textChanged.connect(self.changed)
  r=QHBoxLayout();r.addWidget(button('上传图片',self.upload));r.addWidget(button('粘贴文字',self.paste));r.addStretch();self.words=label('0 words','muted');r.addWidget(self.words);l.addLayout(r)
  self.results=Results();self.results.hide();self.spell_preview=QTextBrowser();self.spell_preview.setMaximumHeight(145);self.spell_preview.hide();l.addWidget(self.spell_preview)
  intensity=FlowLayout();intensity.addWidget(label('批改强度'));self.strength=QComboBox();self.strength.addItem('强 · 原有标准','strong');self.strength.addItem('弱 · 根据实际情况高 0–2 分','weak');intensity.addWidget(self.strength);intensity.addWidget(label('两种模式都保留纠错；弱模式会说明调整依据。','muted'));self.box.addLayout(intensity)
  controls=FlowLayout();self.check=button('1  检查拼写',self.check_spell);self.ignore=button('忽略拼写错误（影响 15%）',self.ignore_spell);self.grade_btn=button('2  开始批改并查看报告',self.submit,True);self.save=button('保存练习',self.save_draft)
  for w in [self.check,self.ignore,self.grade_btn,self.save]:controls.addWidget(w)
  self.export_pdf_btn=button('导出 PDF 报告',self.export_pdf);self.export_pdf_btn.setEnabled(False);self.cancel_btn=button('停止当前任务',self.cancel_task);self.cancel_btn.setEnabled(False);controls.addWidget(self.cancel_btn);controls.addStretch();self.box.addLayout(controls);self.status=label('先检查拼写，再提交批改。','muted');self.box.addWidget(self.status);self.progress=BusyIndicator();self.progress.hide();self.box.addWidget(self.progress)
  self.prompt.textChanged.connect(self.invalidate_report)
  self.reload()
 def reload(self):
  old=self.choice.currentData();self.choice.blockSignals(True);self.choice.clear();self.choice.addItem('自定义题目',{})
  for q in core.questions(self.module):self.choice.addItem(q['title'],q)
  self.choice.blockSignals(False)
  index=next((i for i in range(self.choice.count()) if old and self.choice.itemData(i).get('id')==old.get('id')),1 if self.choice.count()>1 else 0);self.choice.setCurrentIndex(index);self.choose(index)
 def custom(self):self.choice.setCurrentIndex(0);self.prompt.setFocus()
 def choose(self,i):
  self.results.clear_result();self.current=self.choice.itemData(i) or {};self.prompt.setPlainText('\n'.join(line.strip() for line in self.current.get('prompt','').splitlines() if line.strip()));self.last_result=None
  ref=self.current.get('reference','');self.results.ref.setPlainText((('OCR 辅助参考，可能有粘连或双栏混杂，请以清晰 PDF 原页为准。\n\n'+ref) if ref else '扫描版范文/译文：点击“查看参考”阅读清晰原页，或点击“识别参考文字”。')+'\n\n'+core.RUBRIC)
 def changed(self):
  self.invalidate_report()
  self.spell_preview.hide()
  self.revision+=1;self.spell_revision=None;self.ignored=False;self.ignore.setText('忽略拼写错误（影响 15%）');
  if self.last_result:self.results.clear_result()
  if self.correction_baseline is not None:mark_changes(self.editor,self.correction_baseline)
  self.last_result=None;self.words.setText(str(len(self.editor.toPlainText().split()))+' words')
 def invalidate_report(self):
  self.last_report=None
  if hasattr(self,'export_pdf_btn'):self.export_pdf_btn.setEnabled(False)
 def export_pdf(self):
  if self.last_report:self.win.export_pdf_record(self.last_report)
 def open_file(self,key):
  path=self.current.get(key)
  if path and Path(path).exists():QDesktopServices.openUrl(QUrl.fromLocalFile(path))
  else:self.win.message('当前题目没有附带该资料。可在题库中选择一套真题。')
 def busy(self,flag):
  self.jobs+=1 if flag else -1;busy=self.jobs>0;self.progress.setVisible(busy)
  for w in [self.choice,self.editor,self.prompt,self.strength]+self.findChildren(QPushButton):w.setEnabled(not busy)
  self.cancel_btn.setEnabled(busy)
 def task(self,fn,callback,message,progress=False,task_spec=None,cleanup=None):
  if any(isinstance(job,ProcessJob) for job in self.win.running):
   self.win.message('已有识别或批改任务，请先停止或等它完成。')
   if cleanup:cleanup()
   return
  self.status.setText(message);self.busy(True)
  def finished():
   self.busy(False);self.active_job=None
   if cleanup:cleanup()
  def stopped():
   self.status.setText('已停止当前任务，原文保留；取消的结果不会写入或保存。')
   if progress:self.win.workbench.cancelled()
  self.active_job=self.win.run(fn,callback,finished,lambda e:self.task_error(e,progress),progress=self.task_progress if progress else None,task_spec=task_spec,cancelled=stopped)
  if progress:self.win.workbench.stop.setEnabled(True)
 def cancel_task(self):
  if self.active_job and isinstance(self.active_job,ProcessJob):
   self.cancel_btn.setEnabled(False);self.status.setText('正在停止任务…');self.active_job.cancel();self.win.workbench.stop.setEnabled(False)
 def task_progress(self,message):
  self.status.setText(message);self.win.workbench.progress(message)
 def task_error(self,message,is_grade=False):
  self.status.setText(message)
  if is_grade:self.win.workbench.failed(message)
 def upload(self):
  p,_=QFileDialog.getOpenFileName(self,'选择作文图片','','图片 (*.png *.jpg *.jpeg *.bmp *.webp)')
  if p:self.recognize_photo(p,self.editor,'en')
 def upload_prompt(self):
  p,_=QFileDialog.getOpenFileName(self,'选择题目照片','','图片或 PDF (*.png *.jpg *.jpeg *.bmp *.webp *.pdf)')
  if p:self.recognize_photo(p,self.prompt,'zh' if self.module=='翻译' else 'en')
 def recognize_photo(self,path,target,language):
  import tempfile
  temporary=None;original_path=path;is_prompt=target is self.prompt
  if is_prompt:
   from photo_input import PhotoInputDialog
   try:selector=PhotoInputDialog(path,self)
   except Exception as error:self.win.message(str(error));return
   if selector.exec()!=QDialog.Accepted:return
   folder=core.DATA/'ocr-temp';folder.mkdir(exist_ok=True);temporary=tempfile.TemporaryDirectory(dir=folder);path=str(Path(temporary.name)/'selected.png');selector.save(path)
  def complete(report):
   if temporary:report['source_path']=original_path

   report['language']=language;report['is_prompt']=target is self.prompt;dialog=OCRReview(report,self)
   if dialog.exec()!=QDialog.Accepted:self.status.setText('已取消识别写入，原内容保留。');return
   report=dialog.report
   texts=dialog.texts();baseline='\n'.join(line['original'] for line in report['lines']);target.setPlainText('\n'.join(texts));selections=change_selections(target,baseline);offset=0
   if target is self.editor:self.correction_baseline=baseline
   for text,line in zip(texts,report['lines']):
    if line['uncertain'] and text:
     selection=QTextEdit.ExtraSelection();cursor=target.textCursor();cursor.setPosition(offset);cursor.setPosition(offset+len(text.encode('utf-16-le'))//2,QTextCursor.KeepAnchor);selection.cursor=cursor;selection.format.setUnderlineStyle(QTextCharFormat.DashUnderline);selection.format.setUnderlineColor(QColor('#969da8'));selections.append(selection)
    offset+=len(text.encode('utf-16-le'))//2+1
   target.setExtraSelections(selections)
   self.status.setText(f"已写入校对结果 · {report['uncertain_count']} 行曾有疑义，以虚线标识。请再次检查，尤其是手写文字。")
   # Persist question text only after the user's explicit review.
   if target is self.prompt:self.cache('prompt',target.toPlainText())
  def recognize_task():
   try:return core.ocr_prompt(path,language) if is_prompt else core.ocr_detailed(path,language)
   finally:
    if temporary:temporary.cleanup()
  self.task(recognize_task,complete,'正在本地识别选定题面：快速识别 + 低置信度局部重试…' if is_prompt else '正在本地识别手写作答，完成后逐行校对…',task_spec=('ocr_prompt' if is_prompt else 'ocr_detailed',(path,language)),cleanup=temporary.cleanup if temporary else None)
 def paste(self):self.editor.insertPlainText(QApplication.clipboard().text())
 def read_prompt(self):
  p=self.current.get('question_file')
  if not p:self.win.message('请先选择真题。');return
  self.recognize_photo(p,self.prompt,'zh' if self.module=='翻译' else 'en')
 def cache(self,key,text):
  if self.current.get('id'):
   with core.connection() as c:c.execute('UPDATE questions SET '+key+'=? WHERE id=?',(text,self.current['id']))
   self.current[key]=text
 def read_reference(self):
  p=self.current.get('reference_file')
  if not p:self.win.message('当前题目没有参考文件。');return
  self.task(lambda:core.ocr(p),lambda t:(self.cache('reference',t),self.results.ref.setPlainText(t+'\n\n'+core.RUBRIC),self.results.setCurrentIndex(3),self.status.setText('参考识别完成。OCR 文字仅供辅助，请以原页为准。')),'正在识别参考文字…',task_spec=('ocr',p))
 def check_spell(self):
  text=self.editor.toPlainText()
  if not text.strip():self.win.message('请先输入英文。');return
  rev=self.revision
  def complete(errors):
   if rev!=self.revision:return
   self.ignored=False;self.ignore.setText('忽略拼写错误（影响 15%）');self.spell_revision=rev;self.spelling=errors;self.correction_baseline=text
   self.results.errors.setHtml('<p>拼写检查是词典建议。红色为建议改词，姓名和专有名词请自行确认。</p>'+(''.join('<p>• '+html.escape(e['word'])+' → <span style="color:#e34b55;font-weight:600">'+html.escape(', '.join(e['suggestions']) or '暂无建议')+'</span></p>' for e in errors) or '<p>未发现词典外拼写。</p>'))
   self.spell_preview.setHtml(self.results.errors.toHtml());self.spell_preview.show();self.results.setCurrentIndex(1);self.status.setText(f'发现 {len(errors)} 处疑似拼写。可修改后重新检查，或一键忽略并继续。')
  self.task(lambda:core.spellcheck(text),complete,'正在检查拼写…',task_spec=('spellcheck',text))
 def ignore_spell(self):
  if not self.editor.toPlainText().strip():return
  if self.ignored:
   self.ignored=False;self.ignore.setText('忽略拼写错误（影响 15%）');self.status.setText('已恢复普通拼写评分。报告仍保留拼写问题。');return
  self.ignore.setText('恢复普通拼写评分');self.spell_revision=self.revision;self.ignored=True;self.status.setText('已降低拼写影响至 15%：10 处按 1.5 处等效错误考虑，报告仍保留全部拼写问题。')
 def submit(self):
  if not self.editor.toPlainText().strip():self.win.message('请先输入英文。');return
  if not self.prompt.toPlainText().strip():self.win.message('请填写题目，或点击“识别题面”读取扫描真题。');return
  if self.spell_revision!=self.revision:self.win.message('请先检查拼写，或点击“忽略拼写错误”。');return
  payload={'module':self.module,'title':self.current.get('title','自定义题目'),'prompt':self.prompt.toPlainText(),'text':self.editor.toPlainText(),'reference':self.current.get('reference',''),'rubric':core.rubric_for(self.current),'ignore_spelling':self.ignored,'grading_strength':self.strength.currentData()}
  def finish(result):
   self.last_report={'date':datetime.datetime.now().isoformat(timespec='seconds'),'module':self.module,'title':payload['title'],'prompt':payload['prompt'],'original':payload['text'],'score':result['score'],'result':result};self.export_pdf_btn.setEnabled(True)
   result['ignore_spelling']=payload['ignore_spelling'];core.save_record(self.module,payload['title'],payload['prompt'],payload['text'],result);self.last_result=result;self.results.show_result(result,payload['reference']);self.status.setText('批改完成，已自动保存至历史记录。');self.win.refresh_data();self.win.workbench.show_report(self.last_report,payload['reference']);self.win.stack.setCurrentWidget(self.win.workbench)
  if any(isinstance(job,ProcessJob) for job in self.win.running):self.win.message('已有任务，请先停止或等待完成。');return
  self.win.workbench.loading(self,payload);self.win.stack.setCurrentWidget(self.win.workbench)
  self.task(lambda report:core.grade(payload,progress=report),finish,'正在联网批改，请稍候…',progress=True,task_spec=('grade',payload))
 def save_draft(self):
  if not self.editor.toPlainText().strip():self.win.message('请先输入练习内容。');return
  result={'score':None,'review':'未评分练习。联网批改完成后将另存正式结果。','spelling':getattr(self,'spelling',[]) if self.spell_revision==self.revision else [],'rewrite':''}
  core.save_record(self.module,self.current.get('title','自定义题目'),self.prompt.toPlainText(),self.editor.toPlainText(),result);self.win.refresh_data();self.status.setText('练习已保存，未生成分数。')
class Trend(QWidget):
 def __init__(self):super().__init__();self.values=[];self.setMinimumHeight(270)
 def paintEvent(self,event):
  light=core.config().get('theme')=='paper'
  foreground='#252b35' if light else '#f1f2f4';grid='#dce1e8' if light else '#2b2f37';muted='#657080' if light else '#a0a7b4'
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);area=self.rect().adjusted(45,22,-20,-42);p.setPen(QColor('#727987'))
  for value in [0,3,6,9,12,15]:
   y=area.bottom()-area.height()*value/15;p.setPen(QColor(grid));p.drawLine(area.left(),int(y),area.right(),int(y));p.setPen(QColor(muted));p.drawText(8,int(y)+5,str(value))
  if not self.values:p.drawText(area,Qt.AlignCenter,'完成首次批改后，成绩趋势将在这里出现。');return
  pts=[]
  for i,row in enumerate(self.values):pts.append((area.left()+area.width()*i/max(1,len(self.values)-1),area.bottom()-area.height()*row['score']/15))
  p.setPen(QPen(QColor(foreground),2))
  for a,b in zip(pts,pts[1:]):p.drawLine(int(a[0]),int(a[1]),int(b[0]),int(b[1]))
  for i,(x,y) in enumerate(pts):
   p.setBrush(QColor(foreground));p.drawEllipse(int(x)-4,int(y)-4,8,8);p.drawText(int(x)-14,int(y)-12,f"{self.values[i]['score']:g}")
   if i in [0,len(pts)-1]:p.setPen(QColor(muted));p.drawText(int(x)-24,area.bottom()+26,self.values[i]['date'][5:10]);p.setPen(QPen(QColor(foreground),2))
class Window(QMainWindow):
 def __init__(self):
  super().__init__();self.setWindowTitle('AGEssay4');self.resize(1480,960);self.setMinimumSize(760,480);self.setWindowIcon(QIcon(str(core.RESOURCE/'icons/AGEssay4.ico')));self.pool=QThreadPool();self.pool.setMaxThreadCount(2);self.running=[]
  root=QWidget();self.setCentralWidget(root);layout=QHBoxLayout(root);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
  side=QFrame();side.setObjectName('sidebar');side.setMinimumWidth(0);sl=QVBoxLayout(side);sl.setContentsMargins(17,27,17,22);sl.setSpacing(8)
  brand=QHBoxLayout();icon=QLabel();icon.setPixmap(QPixmap(str(core.RESOURCE/'icons/AGEssay4.png')).scaled(36,36,Qt.KeepAspectRatio,Qt.SmoothTransformation));brand.addWidget(icon);name=label('AGEssay4');name.setFont(QFont('Segoe UI',14,QFont.Bold));brand.addWidget(name);sl.addLayout(brand);sl.addWidget(label('CET-4 · 写作与翻译','muted'));sl.addSpacing(28)
  self.stack=QStackedWidget();self.nav=[];self.group=QButtonGroup(self);self.group.setExclusive(True)
  for i,title in enumerate(['首页','作文批改','翻译批改','真题题库','历史记录','成绩分析','设置']):
   b=QPushButton(f'{i+1:02d}   {title}');b.setObjectName('nav');b.setCheckable(True);b.clicked.connect(lambda checked=False,n=i:self.navigate(n));self.group.addButton(b);self.nav.append(b);sl.addWidget(b)
  sl.addStretch();self.profile_nav=button('未登录练习',self.login_account);sl.addWidget(self.profile_nav);self.service=label('●  服务待接通','muted');sl.addWidget(self.service);sl.addWidget(label('VERSION 1.6.0\n本地保存 · 按需联网','muted'));self.side=side;self.side_layout=sl;self.sidebar_scroll=QScrollArea();self.sidebar_scroll.setWidgetResizable(True);self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.sidebar_scroll.setWidget(side);self.sidebar_scroll.setFixedWidth(205);self.sidebar_scroll.setMinimumHeight(0);layout.addWidget(self.sidebar_scroll);layout.addWidget(self.stack,1)
  self.home=self.build_home();self.essay=Practice(self,'作文');self.translation=Practice(self,'翻译');self.bank=self.build_bank();self.history=self.build_history();self.analysis=self.build_analysis();self.settings=self.build_settings()
  for page in [self.home,self.essay,self.translation,self.bank,self.history,self.analysis,self.settings]:self.stack.addWidget(page)
  self.workbench=Workbench(self);self.stack.addWidget(self.workbench)
  self.apply_theme();self.navigate(0);self.refresh_data();self.refresh_bank();self.service.setText('○  正在检查 AI 连接' if core.config()['service_url'] else '○  服务待接通')
  if not core.questions():QTimer.singleShot(200,self.auto_import)
 def check_ai_connection(self):
  if core.config().get('ai_mode') not in ['horde_free','own_api'] and not core.config()['service_url']:return
  def complete(status):self.service.setText(('●  ' if status['available'] else '○  ')+status['message'])
  self.run(core.service_health,complete,error=lambda _:self.service.setText('○  AI 暂时无法连接'))
 def run(self,fn,success,done=lambda:None,error=None,progress=None,task_spec=None,cancelled=None):
  job=ProcessJob(fn,task_spec,with_progress=progress is not None) if task_spec else Job(fn,with_progress=progress is not None);self.running.append(job)
  if progress:job.events.progress.connect(lambda message:progress(message) if not getattr(job,'is_cancelled',False) else None)
  job.events.success.connect(lambda result:success(result) if not getattr(job,'is_cancelled',False) else None);job.events.error.connect(lambda message:(error or self.message)(message) if not getattr(job,'is_cancelled',False) else None)
  if task_spec and cancelled:job.events.cancelled.connect(cancelled)
  def finish():
   done()
   if job in self.running:self.running.remove(job)
  job.events.done.connect(finish);self.pool.start(job);return job
 def resizeEvent(self,event):
  super().resizeEvent(event)
  if hasattr(self,'side'):
   width=180 if self.width()<1100 else 205;self.sidebar_scroll.setFixedWidth(width);self.side_layout.setContentsMargins(10 if width==180 else 17,20,10 if width==180 else 17,18)
 def message(self,msg):QMessageBox.information(self,'AGEssay4',str(msg))
 def navigate(self,index):self.stack.setCurrentIndex(index);self.nav[index].setChecked(True)
 def build_home(self):
  page=Page('每天进步一点。','AGEssay4  /  英文写作与中译英练习空间')
  f,l=card();l.addWidget(label('写得清楚，\n表达才有力量。','hero'));l.addWidget(label('选择真题，完成一次练习。让每次修改都成为下一次进步的起点。','muted'));r=QHBoxLayout();r.addWidget(button('开始作文练习',lambda:self.navigate(1),True));r.addWidget(button('开始翻译练习',lambda:self.navigate(2)));r.addStretch();l.addLayout(r);page.box.addWidget(f)
  row=QHBoxLayout();self.stats=[]
  for title in ['累计训练','近期作文均分','近期翻译均分']:
   f,l=card();l.addWidget(label(title,'muted'));n=label('—','number');self.stats.append(n);l.addWidget(n);row.addWidget(f)
  page.box.addLayout(row);f,l=card();l.addWidget(label('最近练习'));self.recent=label('暂无记录。完成或保存一次练习后，将显示在这里。','muted');l.addWidget(self.recent);page.box.addWidget(f);page.box.addStretch();return page
 def build_bank(self):
  page=Page('真题题库','20 套真题 · 作文与翻译分别整理 · 扫描原页与评分参考可直接打开')
  row=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('搜索年月、套号或已识别题面');self.search.textChanged.connect(self.refresh_bank);row.addWidget(self.search,1);row.addWidget(button('评分知识库',self.show_knowledge));row.addWidget(button('导入资料目录',self.select_import));page.box.addLayout(row)
  self.banktable=QTableWidget(0,3);self.banktable.setHorizontalHeaderLabels(['模块','考试 / 套号','题面状态']);self.banktable.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.banktable.setSelectionBehavior(QAbstractItemView.SelectRows);self.banktable.setEditTriggers(QAbstractItemView.NoEditTriggers);self.banktable.verticalHeader().hide();self.banktable.itemDoubleClicked.connect(lambda _:self.use_question());page.box.addWidget(self.banktable,1)
  r=QHBoxLayout();r.addWidget(button('使用选中题目',self.use_question,True));r.addWidget(button('打开题面',lambda:self.bank_file('question_file')));r.addWidget(button('打开参考答案',lambda:self.bank_file('reference_file')));r.addWidget(button('打开评分标准',lambda:self.bank_file('rubric_file')));r.addStretch();page.box.addLayout(r);self.bankstatus=label('','muted');page.box.addWidget(self.bankstatus);return page
 def refresh_bank(self):
  if not hasattr(self,'banktable'):return
  self.bank_rows=core.questions(search=self.search.text());self.banktable.setRowCount(len(self.bank_rows))
  for i,q in enumerate(self.bank_rows):
   for j,value in enumerate([q['module'],q['title'],'文字可用' if q['prompt'] else '扫描原页 · 可 OCR']):self.banktable.setItem(i,j,QTableWidgetItem(value))
  self.bankstatus.setText(f'共 {len(self.bank_rows)} 条模块题目。扫描版请在练习页校对 OCR；参考范文不等于官方唯一答案。')
 def selected_question(self):
  row=self.banktable.currentRow();return self.bank_rows[row] if 0<=row<len(self.bank_rows) else None
 def bank_file(self,key):
  q=self.selected_question()
  if q and q.get(key):QDesktopServices.openUrl(QUrl.fromLocalFile(q[key]))
  else:self.message('请选中有对应资料的题目。')
 def use_question(self):
  q=self.selected_question()
  if not q:return
  page=self.essay if q['module']=='作文' else self.translation
  if page.jobs:self.message('该模块正在处理任务，请稍候再切换题目。');return
  for i in range(page.choice.count()):
   if page.choice.itemData(i).get('id')==q['id']:page.choice.setCurrentIndex(i);break
  self.navigate(1 if q['module']=='作文' else 2)
 def auto_import(self):
  configured=Path(core.config()['materials_dir']);desktop=Path.home()/'Desktop'
  folders=[configured] if configured.exists() else [p for p in desktop.glob('*') if p.is_dir() and ('四级' in p.name or 'CET' in p.name.upper())]
  if folders:self.import_folder(str(folders[0]))
 def select_import(self):
  folder=QFileDialog.getExistingDirectory(self,'选择真题资料目录',core.config()['materials_dir'])
  if folder:self.import_folder(folder)
 def import_folder(self,folder):
  self.bankstatus.setText('正在整理资料，请稍候…')
  def done(count):
   cfg=core.config();cfg['materials_dir']=folder;core.save_config(cfg);self.essay.reload();self.translation.reload();self.refresh_bank();self.pathlabel.setText(folder);self.message(f'整理完成：发现 {count} 条作文/翻译题目。重复题目已自动跳过。')
  self.run(lambda:core.import_materials(folder),done)
 def build_history(self):
  page=Page('历史记录','每次练习都保存在本地，包括题目、原文、分数和修改稿。')
  self.historytable=QTableWidget(0,4);self.historytable.setHorizontalHeaderLabels(['日期','模块','题目','分数']);self.historytable.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch);self.historytable.setSelectionBehavior(QAbstractItemView.SelectRows);self.historytable.setEditTriggers(QAbstractItemView.NoEditTriggers);self.historytable.verticalHeader().hide();self.historytable.itemDoubleClicked.connect(lambda _:self.history_detail());page.box.addWidget(self.historytable,1)
  row=QHBoxLayout();row.addWidget(button('查看记录',self.history_detail,True));row.addWidget(button('继续练习',self.resume));row.addWidget(button('导出 PDF 报告',lambda:self.export_pdf_record(),True));row.addWidget(button('导出记录 TXT',self.export_record));row.addStretch();page.box.addLayout(row);return page
 def selected_record(self):
  i=self.historytable.currentRow();return self.history_rows[i] if 0<=i<len(self.history_rows) else None
 def history_detail(self):
  rec=self.selected_record()
  if not rec:return
  d=QDialog(self);d.setWindowTitle('练习记录 · '+rec['title']);d.resize(880,680);l=QVBoxLayout(d);l.addWidget(label(rec['title'],'heading'));tabs=QTabWidget();tabs.addTab(textview(rec['prompt']+'\n\n'+rec['original']),'题目与原文');result=Results();result.show_result(json.loads(rec['result']));tabs.addTab(result,'批改结果');l.addWidget(tabs);l.addWidget(button('关闭',d.accept));d.exec()
 def resume(self):
  rec=self.selected_record()
  if not rec:return
  page=self.essay if rec['module']=='作文' else self.translation
  if page.jobs:self.message('该模块正在处理任务，请稍候再载入练习。');return
  page.custom();page.prompt.setPlainText(rec['prompt']);page.editor.setPlainText(rec['original']);self.navigate(1 if rec['module']=='作文' else 2)
 def export_record(self):
  rec=self.selected_record()
  if not rec:return
  p,_=QFileDialog.getSaveFileName(self,'导出练习',str(core.ROOT/'练习记录.txt'),'文本 (*.txt)')
  if p:
   result=json.loads(rec['result']);Path(p).write_text(rec['date']+'\n'+rec['module']+' '+rec['title']+'\n\n题目\n'+rec['prompt']+'\n\n原文\n'+rec['original']+'\n\n批改结果\n'+json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');self.message('记录已导出。')
 def export_pdf_record(self,record=None):
  import accounts
  rec=record or self.selected_record()
  if not rec:self.message('请先选择一条记录，或完成一次批改。');return
  directory=core.ROOT/'reports';directory.mkdir(exist_ok=True);name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',rec.get('title','批改报告'))[:75] or '批改报告'
  path,_=QFileDialog.getSaveFileName(self,'导出批改报告',str(directory/(name+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M')+'.pdf')),'PDF (*.pdf)')
  if not path:return
  from pdf_report import export
  profile=accounts.current();snapshot=json.loads(json.dumps(rec))
  self.run(lambda:export(snapshot,path,profile),lambda p:self.message('PDF 已导出：\n'+p))
 def show_knowledge(self):
  from knowledge_ui import KnowledgeDialog
  KnowledgeDialog(self).exec()
 def build_analysis(self):
  page=Page('看见你的进步','仅统计已完成批改的真实成绩，未评分练习不参与均分和趋势。')
  r=QHBoxLayout();self.modulefilter=QComboBox();self.modulefilter.addItems(['作文','翻译']);self.modulefilter.currentTextChanged.connect(self.refresh_analysis);r.addWidget(self.modulefilter);r.addStretch();self.analysisstat=label('','muted');r.addWidget(self.analysisstat);page.box.addLayout(r)
  f,l=card();l.addWidget(label('最近 12 次 · 15 分制'));self.chart=Trend();l.addWidget(self.chart,1);page.box.addWidget(f,2);f,l=card();l.addWidget(label('高频问题'));self.errorstats=label('完成批改后统计问题类型。','muted');l.addWidget(self.errorstats);page.box.addWidget(f,1);return page
 def refresh_analysis(self):
  if not hasattr(self,'chart'):return
  rows=[r for r in core.records() if r['module']==self.modulefilter.currentText() and r['score'] is not None];self.chart.values=list(reversed(rows[:12]));self.chart.update()
  avg=sum(r['score'] for r in rows[:10])/min(10,len(rows)) if rows else None
  delta=''
  if len(rows)>10:
   old=rows[10:20];delta=f" · 较前期 {avg-sum(r['score'] for r in old)/len(old):+.1f}"
  self.analysisstat.setText(f'已评分 {len(rows)} 次 · 近期均分 '+(f'{avg:.1f} / 15'+delta if avg is not None else '—'))
  keys={'spelling':'拼写','grammar':'语法','content':'内容','expression':'表达','omissions':'漏译','mistranslations':'错译','additions':'增译'};counts={k:sum(len(json.loads(r['result']).get(k,[])) for r in rows) for k in keys};self.errorstats.setText('   /   '.join(f'{keys[k]}  {v} 次' for k,v in sorted(counts.items(),key=lambda x:-x[1])) if rows else '完成批改后统计问题类型。')
 def build_settings(self):
  page=Page('设置','清晰、简单。训练资料和记录由你掌握。')
  outer=page.box;content=QWidget();page.box=QVBoxLayout(content);page.box.setContentsMargins(0,0,12,0);page.box.setSpacing(16)
  f,l=card();l.addWidget(label('个人账号'));row=QHBoxLayout();self.profile_avatar=QLabel();self.profile_avatar.setFixedSize(58,58);row.addWidget(self.profile_avatar);self.profile_name=label('未登录练习','muted');self.profile_name.setTextFormat(Qt.PlainText);row.addWidget(self.profile_name,1);row.addWidget(button('修改名字 / 头像 / 密码',self.edit_profile));row.addWidget(button('登录 / 切换账号',self.login_account));l.addLayout(row);page.box.addWidget(f)
  f,l=card();l.addWidget(label('资料目录'));self.pathlabel=label(core.config()['materials_dir'],'muted');l.addWidget(self.pathlabel);r=QHBoxLayout();r.addWidget(button('选择并整理资料',self.select_import));r.addWidget(button('扫描桌面资料',self.scan_desktop));r.addStretch();l.addLayout(r);page.box.addWidget(f)
  f,l=card();l.addWidget(label('本地数据'));self.dblabel=label(core.config()['database_path'],'muted');l.addWidget(self.dblabel);r=QHBoxLayout();r.addWidget(button('备份数据库',self.do_backup));r.addWidget(button('恢复备份',self.do_restore));r.addWidget(button('迁移数据库',self.move_database));r.addStretch();l.addLayout(r);page.box.addWidget(f)
  f,l=card();l.addWidget(label('AI 接入'));self.ai_label=label('','muted');l.addWidget(self.ai_label);row=QHBoxLayout();row.addWidget(button('选择内置 / 自己的 API',self.configure_ai));row.addWidget(button('检查 AI 连接',self.check_ai_connection));row.addWidget(button('简易接入教程',self.show_ai_guide));l.addLayout(row);page.box.addWidget(f);self.refresh_ai_label()
  f,l=card();l.addWidget(label('外观'));self.themechoice=QComboBox();self.themechoice.addItem('Midnight · 黑白极简','midnight');self.themechoice.addItem('Contrast · 高对比黑白','contrast');self.themechoice.addItem('Paper · 白底黑字','paper');self.themechoice.setCurrentIndex({'midnight':0,'contrast':1,'paper':2}.get(core.config().get('theme'),0));self.themechoice.currentIndexChanged.connect(self.set_theme);l.addWidget(self.themechoice);l.addWidget(label('黑、白、灰的统一界面。图标采用 A 与批改对勾融合的几何符号。\nAGEssay4 1.6.0  ·  CET-4 练习工具','muted'));page.box.addWidget(f);page.box.addStretch();scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(content);outer.addWidget(scroll);self.refresh_profile();return page
 def refresh_profile(self):
  import accounts
  user=accounts.current();self.profile_nav.setText(user['display_name'] if user else '未登录练习')
  if hasattr(self,'profile_name'):
   self.profile_name.setText((user['display_name']+'\n本地账号：'+user['username']) if user else '未登录 · 使用独立的未登录记录')
   self.profile_avatar.clear()
   if user and user['avatar']:self.profile_avatar.setPixmap(QPixmap(user['avatar']).scaled(58,58,Qt.KeepAspectRatio,Qt.SmoothTransformation))
   else:self.profile_avatar.setText('AG4');self.profile_avatar.setAlignment(Qt.AlignCenter)
 def clear_practice(self):
  self.workbench.clear()
  for page in [self.essay,self.translation]:page.editor.clear();page.results.clear_result();page.last_result=None;page.invalidate_report()
 def login_account(self,startup=False):
  if self.running and not startup:self.message('请等待当前任务完成后切换账号。');return False
  if not startup and any(page.editor.toPlainText().strip() for page in [self.essay,self.translation]):
   if QMessageBox.question(self,'切换账号','切换会清空当前编辑框。请先保存未完成练习。继续？')!=QMessageBox.Yes:return False
  from account_ui import LoginDialog
  if LoginDialog(self).exec()!=QDialog.Accepted:return False
  self.clear_practice();self.refresh_profile();self.refresh_data();return True
 def edit_profile(self):
  import accounts
  if self.running:self.message('请等待当前任务完成。');return
  if not accounts.current():self.login_account();return
  from account_ui import ProfileDialog
  if ProfileDialog(self).exec()==QDialog.Accepted:self.refresh_profile()
 def refresh_ai_label(self):
  cfg=core.config();mode=cfg.get('ai_mode')
  self.ai_label.setText(('内置免费版 · AI Horde 社区节点，可能排队。' if mode=='horde_free' else '自己的 API · '+cfg.get('api_model','未设置模型') if mode=='own_api' else '旧版公共接口 / 自定义网关。可点击下面按钮重新选择。')+'\n作答文字会发送至所选服务；本地 OCR 不上传。AI 图片复核上传前单独确认。')
 def configure_ai(self):
  from ai_setup import AISetupDialog
  dialog=AISetupDialog(self)
  if dialog.exec()==QDialog.Accepted:self.refresh_ai_label();self.check_ai_connection()
 def show_ai_guide(self):
  dialog=QDialog(self);dialog.setWindowTitle('API 简易教程');dialog.resize(850,660);box=QVBoxLayout(dialog);view=QTextBrowser();view.setOpenExternalLinks(True);path=core.RESOURCE/'assets/AI-接入教程.html';view.setHtml(path.read_text(encoding='utf8') if path.exists() else '进入设置中的 AI 接入，选择服务商、填写密钥和模型，测试后保存。');box.addWidget(view);box.addWidget(button('关闭',dialog.accept));dialog.exec()
 def set_theme(self):
  cfg=core.config();cfg['theme']=self.themechoice.currentData();core.save_config(cfg);self.apply_theme()
 def apply_theme(self):
  style=STYLE
  if core.config().get('theme')=='contrast':
   for old,new in [('#101113','#000000'),('#0b0c0e','#050505'),('#181a1e','#121212'),('#2a2d33','#676767'),('#979ba5','#c6c6c6')]:style=style.replace(old,new)
  if core.config().get('theme')=='paper':
   import re
   colors={'#101113':'#fafafa','#f4f4f5':'#17191d','#0b0c0e':'#f1f2f4','#24262b':'#e3e5e9','#979ba5':'#656b75','#181a1e':'#ffffff','#2a2d33':'#dce0e6','#202227':'#ffffff','#35383f':'#c5cbd3','#2c2f35':'#eceff3','#676b75':'#777e89','#383b43':'#e1e5eb','#666b75':'#969ca5','#1b1d21':'#edf0f3','#25272c':'#dce0e5','#f0f0f2':'#17191d','#fff':'#30343a','#999ea8':'#636a75','#1b1d22':'#e9ecf0','#15171b':'#ffffff','#33363d':'#cdd2d9','#4a4e58':'#cad4e3','#9096a1':'#777f8b','#363a43':'#dce3ed','#30333a':'#d9dfe6','#a9adb6':'#666d77','#292c33':'#e3e8ef','#262930':'#e1e5eb','#343842':'#dde5f0','#1b1e23':'#f5f6f8','#24272e':'#eef0f4','#b3b8c3':'#454d59','#14161a':'#edf0f3','#454a54':'#b5bdc9','#23262d':'#e6eaf0','#c1c6d0':'#555f70','#2c3039':'#ffffff','#666':'#a7afbb'}
   style=re.sub(r'#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}',lambda m:colors.get(m.group(),m.group()),style)
   style+='QPushButton#primary{color:white;} QPushButton#nav:checked,QTabBar::tab:selected,QToolTip,QTableWidget::item:selected{color:#17191d;} QTableWidget{selection-color:#17191d;}'
  QApplication.instance().setStyleSheet(style)
  if hasattr(self,'chart'):self.chart.update()
 def move_database(self):
  if self.running:self.message('请等待当前任务完成后迁移数据库。');return
  p,_=QFileDialog.getSaveFileName(self,'选择新数据库位置',str(core.DATA/'ageessay-new.sqlite3'),'数据库 (*.sqlite3)')
  if not p:return
  if Path(p).exists():self.message('请选择尚不存在的新文件。读取已有备份请使用“恢复备份”。');return
  def finish(_):
   cfg=core.config();cfg['database_path']=p;core.save_config(cfg);self.dblabel.setText(p);self.refresh_data();self.message('数据库已迁移。原数据库保留。')
  self.run(lambda:core.backup(p),finish)
 def scan_desktop(self):
  folders=[p for p in (Path.home()/'Desktop').glob('*') if p.is_dir() and ('四级'in p.name or 'CET'in p.name.upper())]
  if folders:self.import_folder(str(folders[0]))
  else:self.message('桌面没有找到四级资料文件夹。请手动选择资料目录。')
 def do_backup(self):
  p,_=QFileDialog.getSaveFileName(self,'备份数据库',str(core.ROOT/'data'/('AGEssay-backup-'+datetime.date.today().isoformat()+'.sqlite3')),'数据库 (*.sqlite3)')
  if p:self.run(lambda:core.backup(p),lambda _:self.message('备份完成。题库文件请另外保留 materials 文件夹。'))
 def do_restore(self):
  p,_=QFileDialog.getOpenFileName(self,'恢复数据库备份','','数据库 (*.sqlite3)')
  if not p:return
  if QMessageBox.question(self,'恢复备份','恢复将替换当前题库和历史。软件会先自动备份当前数据库。')!=QMessageBox.Yes:return
  def work():core.backup(str(core.DATA/('before-restore-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')));core.restore(p)
  def restored(_):
   import accounts
   accounts.logout(forget=True);self.clear_practice();self.essay.reload();self.translation.reload();self.refresh_bank();self.refresh_profile();self.refresh_data();self.message('恢复完成。为避免账号混淆，已退出登录，请重新登录。')
  self.run(work,restored)
 def refresh_data(self):
  if not hasattr(self,'historytable'):return
  rows=core.records();self.history_rows=rows;self.stats[0].setText(str(len(rows)))
  for i,module in enumerate(['作文','翻译'],1):
   vals=[r['score'] for r in rows if r['module']==module and r['score'] is not None][:10];self.stats[i].setText(f'{sum(vals)/len(vals):.1f} / 15' if vals else '—')
  self.recent.setText('\n\n'.join(r['date'].replace('T','  ')+'   '+r['module']+'   '+r['title']+'   '+(f"{r['score']:g} / 15" if r['score'] is not None else '未评分') for r in rows[:3]) or '暂无记录。完成或保存一次练习后，将显示在这里。')
  self.historytable.setRowCount(len(rows))
  for i,r in enumerate(rows):
   for j,v in enumerate([r['date'].replace('T',' '),r['module'],r['title'],f"{r['score']:g} / 15" if r['score'] is not None else '未评分']):self.historytable.setItem(i,j,QTableWidgetItem(v))
  self.refresh_analysis()
 def closeEvent(self,event):
  if self.running:self.message('任务正在进行，请等待完成后关闭。');event.ignore()
  else:event.accept()
def main():
 global APP
 APP=QApplication(sys.argv);APP.setApplicationName('AGEssay4');APP.setStyle('Fusion');APP.setStyleSheet(STYLE);APP.setFont(QFont('Segoe UI Variable',11))
 from ui_adaptation import install
 install(APP)
 import accounts
 if not any(flag.startswith('--') for flag in sys.argv[1:]):accounts.restore_session()
 win=Window()
 if not any(flag.startswith('--') for flag in sys.argv[1:]):
  if not accounts.current() and not win.login_account(startup=True):return 0
  QTimer.singleShot(100,win.check_ai_connection)
 win.show()
 if not any(flag.startswith('--') for flag in sys.argv[1:]) and core.config().get('ai_show_on_startup',True):QTimer.singleShot(250,win.configure_ai)
 if sys.platform=='win32':
  try:
   import ctypes
   dark=ctypes.c_int(1);ctypes.windll.dwmapi.DwmSetWindowAttribute(int(win.winId()),20,ctypes.byref(dark),ctypes.sizeof(dark))
  except Exception:pass
 if '--task-smoke-test' in sys.argv:
  import time
  state={'ok':False,'ocr':[],'unexpected_result':False,'errors':[]};count_before=len(core.records())
  def write_task_report():
   state['history_unchanged']=len(core.records())==count_before
   state['original_unchanged']=win.essay.editor.toPlainText()=='Cancellation fixture text.'
   state['ok']=bool(len(state['ocr'])==2 and not state['errors'] and not state['unexpected_result'] and state['history_unchanged'] and state['original_unchanged'] and state.get('cancelled'))
   (core.ROOT/'build/exe-task-test.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8');APP.quit()
  def cancel_probe():
   win.essay.editor.setPlainText('Cancellation fixture text.');win.essay.task(lambda:None,lambda value:state.update(unexpected_result=True),'取消测试',task_spec=('probe',20))
   job=win.essay.active_job;started=time.monotonic();requested=[False]
   timer=QTimer(win);timer.setInterval(30)
   def poll():
    if not requested[0] and job.process is not None and job.process.pid is not None:
     state['worker_pid']=job.process.pid;requested[0]=True;win.essay.cancel_task()
    if not win.running:
     timer.stop();state['cancelled']=job.is_cancelled;state['cancel_seconds']=round(time.monotonic()-started,3);write_task_report()
    elif time.monotonic()-started>12:
     timer.stop();job.cancel();state['errors'].append('Cancellation deadline exceeded');QTimer.singleShot(3000,write_task_report)
   timer.timeout.connect(poll);timer.start()
  def next_ocr(index=0):
   if index==2:QTimer.singleShot(100,cancel_probe);return
   language=['en','zh'][index]
   def completed(report):
    state['ocr'].append({'language':language,'text':report['text'],'seconds':report['seconds']});QTimer.singleShot(100,lambda:next_ocr(index+1))
   def failed(error):state['errors'].append(error);QTimer.singleShot(100,write_task_report)
   win.run(lambda:None,completed,error=failed,task_spec=('ocr_prompt',(str(core.ROOT/'build/ocr15'/f'{language}-blur.png'),language)))
  QTimer.singleShot(700,next_ocr)
 if '--prompt-smoke-test' in sys.argv:
  def start_prompt_test():
   def work():
    reports=[]
    for language in ['en','zh']:
     r=core.ocr_prompt(core.ROOT/'build/ocr15'/f'{language}-blur.png',language);reports.append({'language':language,'text':r['text'],'seconds':r['seconds'],'uncertain_count':r['uncertain_count']})
    return reports
   def done(reports):
    (core.ROOT/'build/installed-prompt-test.json').write_text(json.dumps({'ok':True,'reports':reports},ensure_ascii=False,indent=2),encoding='utf8');QTimer.singleShot(100,APP.quit)
   def failed(error):
    (core.ROOT/'build/installed-prompt-test.json').write_text(json.dumps({'ok':False,'error':error},ensure_ascii=False),encoding='utf8');QTimer.singleShot(100,APP.quit)
   win.run(work,done,error=failed)
  QTimer.singleShot(700,start_prompt_test)
 if '--pdf-smoke-test' in sys.argv:
  def pdf_test():
   try:
    import pdf_report,scoring_knowledge
    result=pdf_report.export({'module':'作文','title':'安装版 PDF 验证','prompt':'Write about reading.','original':'Reading helps students learn.','result':{'score':11,'review':'中文字体验证。此分数仅用于安装验证。','rewrite':'Reading helps students learn.','engine':'安装验证，非实际评分'}},core.ROOT/'build/installed-pdf-test.pdf')
    report={'ok':True,'path':result,'samples':len(scoring_knowledge.load()['samples'])}
   except Exception:report={'ok':False,'error':traceback.format_exc()}
   (core.ROOT/'build/installed-pdf-test.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8');APP.quit()
  QTimer.singleShot(700,pdf_test)
 if '--ai-smoke-test' in sys.argv:
  payload={'module':'翻译','title':'安装版联网诊断（不保存历史）','prompt':'立春表示春天的开始。在春暖花开的日子里，人们常常外出游玩，欣赏春天的美景。','text':'Start of Spring mean spring is begin. People go outsides and enjoys beautiful scenery in warm spring days.','reference':'','rubric':core.RUBRIC,'ignore_spelling':False}
  def start_ai_test():
   def finished(result):
    (core.ROOT/'build/installed-ai-test.json').write_text(json.dumps({'ok':True,'result':result},ensure_ascii=False,indent=2),encoding='utf-8');QTimer.singleShot(100,APP.quit)
   def failed(error):
    (core.ROOT/'build/installed-ai-test.json').write_text(json.dumps({'ok':False,'error':error},ensure_ascii=False,indent=2),encoding='utf-8');QTimer.singleShot(100,APP.quit)
   win.run(lambda:core.grade(payload),finished,error=failed)
  QTimer.singleShot(800,start_ai_test)
 if '--diagnostics' in sys.argv:
  def diagnostics():
   import ctypes
   from ctypes import wintypes
   class Counters(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(x,ctypes.c_size_t) for x in ['PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
   def memory():
    ctypes.windll.kernel32.GetCurrentProcess.restype=wintypes.HANDLE;ctypes.windll.psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD];values=Counters();values.cb=ctypes.sizeof(values);ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(values),values.cb);return round(values.WorkingSetSize/1048576,1)
   report={'idle_memory_mb':memory(),'pages':win.stack.count(),'questions':len(core.questions())}
   try:
    report['spelling']=core.spellcheck('Students recieve useful advice.');report['ocr']=core.ocr(str(core.ROOT/'build/ocr-test.png'));report['ocr_memory_mb']=memory();report['ok']=bool(report['spelling']) and 'Students' in report['ocr']
   except Exception:report['error']=traceback.format_exc();report['ok']=False
   (core.ROOT/'build/exe-diagnostics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');APP.quit()
  QTimer.singleShot(700,diagnostics)
 if '--screenshots' in sys.argv:
  def shots():
   out=core.ROOT/'build/screenshots';out.mkdir(exist_ok=True)
   for i,name in enumerate(['home','essay','translation','bank','history','analysis','settings']):win.navigate(i);APP.processEvents();win.grab().save(str(out/(name+'.png')))
   APP.quit()
  QTimer.singleShot(800,shots)
 if '--smoke-test' in sys.argv:
  def smoke():
   (core.ROOT/'build/exe-smoke.json').write_text(json.dumps({'app':'AGEssay4','questions':len(core.questions()),'pages':win.stack.count(),'native':True}),encoding='utf-8');APP.quit()
  QTimer.singleShot(1800,smoke)
 return APP.exec()
if __name__=='__main__':
 import multiprocessing
 multiprocessing.freeze_support()
 sys.exit(main())
