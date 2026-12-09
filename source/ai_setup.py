"""Native AI choice and simple provider setup; the key never appears in config."""
import urllib.parse
from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import *
import core,api_client,credential_store

class CurrentPageStack(QStackedWidget):
 def sizeHint(self):return self.currentWidget().sizeHint() if self.currentWidget() else super().sizeHint()
 def minimumSizeHint(self):return self.currentWidget().minimumSizeHint() if self.currentWidget() else super().minimumSizeHint()

class AISetupDialog(QDialog):
 def __init__(self,parent):
  super().__init__(parent);self.host=parent;self.jobs=0;self.setWindowTitle('AGEssay4 · 选择 AI 接入');self.resize(960,850)
  box=QVBoxLayout(self);box.setContentsMargins(28,24,28,24);box.setSpacing(14)
  heading=QLabel('选择你的批改方式');heading.setObjectName('heading');box.addWidget(heading)
  subtitle=QLabel('随时可以在「设置 → AI 接入」中切换。题目与作答会发送至所选服务；本地 OCR 不上传，AI 图片复核须单独确认。');subtitle.setWordWrap(True);subtitle.setObjectName('muted');box.addWidget(subtitle)
  row=QHBoxLayout();self.free=QRadioButton('内置免费版');self.own=QRadioButton('使用自己的 API');row.addWidget(self.free);row.addWidget(self.own);row.addStretch();box.addLayout(row)
  self.stack=CurrentPageStack();self.stack.layout().setSizeConstraint(QLayout.SetNoConstraint);self.stack.currentChanged.connect(lambda:self.stack.updateGeometry());box.addWidget(self.stack,1)
  freepage=QWidget();layout=QVBoxLayout(freepage);layout.setSpacing(16)
  text=QLabel('AI Horde · 免费社区服务\n\n无需账号和 API Key，优先选择在线的通用 Gemma 模型。\n模型由社区志愿者运行，作答文字会发送至志愿者节点。\n评分用于四级练习；社区节点、模型版本和质量会变化。\n\n免费版分步生成评分、代表性纠错和完整修改稿，评语较精简。\n繁忙时需要排队，最长等待约六分钟；不会自动转为收费服务。\n可以选择自己的 API，使用官方服务与更强的模型。');text.setWordWrap(True);layout.addWidget(text);layout.addStretch();self.stack.addWidget(freepage)
  ownpage=QWidget();layout=QVBoxLayout(ownpage);layout.setSpacing(12);form=QFormLayout();form.setSpacing(12)
  self.provider=QComboBox()
  for preset in api_client.PRESETS:self.provider.addItem(preset['name'],preset)
  self.url=QLineEdit();self.url.setPlaceholderText('例如 https://api.groq.com/openai/v1')
  self.model=QComboBox();self.model.setEditable(True);self.model.setPlaceholderText('从服务商复制模型名称')
  self.key=QLineEdit();self.key.setEchoMode(QLineEdit.Password);self.key.setPlaceholderText('粘贴 API Key；已保存的同一服务密钥可留空保留')
  form.addRow('服务商',self.provider);form.addRow('API 地址',self.url);form.addRow('模型名称',self.model);form.addRow('API Key',self.key);layout.addLayout(form)
  self.json_mode=QCheckBox('使用 JSON 输出模式（服务商不支持时取消）');self.json_mode.setChecked(core.config().get('api_json_mode',True));layout.addWidget(self.json_mode)
  self.vision=QCheckBox('启用 AI 图片复核（仅支持图片输入的模型可用，上传前会询问）');self.vision.setChecked(core.config().get('api_vision_enabled',False));layout.addWidget(self.vision)
  self.vision_model=QLineEdit(core.config().get('api_vision_model',''));self.vision_model.setPlaceholderText('图片复核模型名称；留空使用上面的模型（需支持图片）');layout.addWidget(self.vision_model)
  keynote=QLabel('密钥按 Windows 当前用户加密保存，仅在本机解密调用。更换服务商需要对应密钥。');keynote.setWordWrap(True);keynote.setObjectName('muted');layout.addWidget(keynote)
  links=QHBoxLayout();self.account=QPushButton('打开服务商 / 获取 Key');self.account.clicked.connect(self.open_account);self.fetch=QPushButton('获取模型列表');self.fetch.clicked.connect(self.fetch_models);links.addWidget(self.account);links.addWidget(self.fetch);layout.addLayout(links)
  self.guide=QTextBrowser();self.guide.setOpenExternalLinks(True);self.guide.setMinimumHeight(180);layout.addWidget(self.guide,1);self.stack.addWidget(ownpage)
  self.status=QLabel('请选择接入方式。');self.status.setWordWrap(True);self.status.setObjectName('muted');box.addWidget(self.status)
  self.remember=QCheckBox('记住选择，下次启动直接进入');self.remember.setChecked(not core.config().get('ai_show_on_startup',True));box.addWidget(self.remember)
  row=QHBoxLayout();self.test=QPushButton('测试连接');self.test.clicked.connect(self.test_connection);row.addWidget(self.test);self.close_button=QPushButton('稍后设置');self.close_button.clicked.connect(self.reject);row.addStretch();row.addWidget(self.close_button);self.save=QPushButton('保存并进入');self.save.setObjectName('primary');self.save.clicked.connect(self.save_settings);row.addWidget(self.save);box.addLayout(row)
  self.provider.currentIndexChanged.connect(self.apply_preset);self.free.toggled.connect(self.mode_changed)
  cfg=core.config();self.provider.setCurrentIndex(next((i for i,p in enumerate(api_client.PRESETS) if p['id']==cfg.get('api_provider')),0));self.apply_preset()
  if cfg.get('api_url'):self.url.setText(cfg['api_url'])
  if cfg.get('api_model'):self.model.setEditText(cfg['api_model'])
  self.own.setChecked(cfg.get('ai_mode')=='own_api');self.free.setChecked(cfg.get('ai_mode')!='own_api');self.mode_changed()
 def mode_changed(self):
  self.stack.setCurrentIndex(0 if self.free.isChecked() else 1);self.status.setText('免费版可能排队，具体可用性请测试。' if self.free.isChecked() else '连接测试会发送少量测试文字，按所选服务商规则消耗额度。')
  self.stack.setFixedHeight(self.stack.currentWidget().sizeHint().height())
 def apply_preset(self):
  preset=self.provider.currentData()
  if not preset:return
  self.url.setText(preset['url']);self.model.clear();self.model.setEditText(preset['model']);self.account.setEnabled(bool(preset['site']))
  self.guide.setHtml('<h3>三步接入</h3><p>1. 打开服务商，注册账号，在 API Keys 页面创建并复制密钥。</p><p>2. 在这里填入 API 地址、平台支持的模型名称和密钥。模型与免费额度以控制台为准，网页聊天免费不代表 API 免费。</p><p>3. 点击「测试连接」，成功后保存。模型名称不确定时使用「获取模型列表」。</p><p>401：密钥问题；402：额度不足；404：地址/模型不对；429：限流。</p><p>'+('<a href="'+preset['docs']+'">查看服务商官方教程</a>' if preset['docs'] else '自定义接口须兼容 Chat Completions。可填根地址或完整 /chat/completions 地址。本机接口可用 http://localhost。')+'</p>')
 def open_account(self):QDesktopServices.openUrl(QUrl(self.provider.currentData()['site']))
 def candidate(self,require_model=True):
  url=self.url.text().strip();api_client.endpoint(url);cfg={**core.config(),'api_url':url,'api_model':self.model.currentText().strip(),'api_provider':self.provider.currentData()['id'],'api_json_mode':self.json_mode.isChecked(),'ai_mode':'own_api'}
  if require_model and not cfg['api_model']:raise ValueError('请输入或选择模型名称。')
  cfg.update(api_vision_enabled=self.vision.isChecked(),api_vision_model=self.vision_model.text().strip())
  host=urllib.parse.urlsplit(url).hostname;key=self.key.text().strip() or credential_store.load_key(host)
  if not key and host not in ['localhost','127.0.0.1','::1']:raise ValueError('请填写对应服务商的 API Key。切换服务商不会沿用其他服务的密钥。')
  return cfg,key
 def busy(self,flag):
  self.jobs+=1 if flag else -1
  for widget in [self.test,self.save,self.close_button,self.provider,self.url,self.model,self.key,self.fetch,self.free,self.own]:widget.setEnabled(self.jobs==0)
 def work(self,fn,success):
  self.busy(True);self.status.setText('正在连接服务…');self.host.run(fn,success,lambda:self.busy(False),lambda error:self.status.setText(error))
 def test_connection(self):
  if self.free.isChecked():
   import horde_ai
   def test():
    import time
    model=horde_ai.select_model();horde_ai.generate('Reply with OK only.',model,time.monotonic()+90);return {'message':'免费服务真实调用成功 · '+model+'；完整批改仍需排队。'}
   self.work(test,lambda result:self.status.setText(result['message']));return
  try:cfg,key=self.candidate()
  except ValueError as e:self.status.setText(str(e));return
  self.work(lambda:api_client.test_connection(cfg,key),lambda result:self.status.setText(result['message']))
 def fetch_models(self):
  try:cfg,key=self.candidate(False)
  except ValueError as e:self.status.setText(str(e));return
  def finish(rows):
   old=self.model.currentText();self.model.clear();self.model.addItems(rows)
   if old in rows:self.model.setCurrentText(old)
   self.status.setText(f'已取得 {len(rows)} 个模型。请选择账号支持的模型；价格和额度以平台为准。')
  self.work(lambda:api_client.models(cfg,key),finish)
 def save_settings(self):
  try:
   if self.free.isChecked():cfg=core.config();cfg.update(ai_mode='horde_free',service_url='https://aihorde.net')
   else:
    cfg,key=self.candidate()
    if self.key.text().strip():credential_store.save_key(key,urllib.parse.urlsplit(cfg['api_url']).hostname)
    cfg['service_url']=cfg['api_url']
   cfg['ai_setup_done']=True;cfg['ai_show_on_startup']=not self.remember.isChecked();core.save_config(cfg);self.key.clear();self.accept()
  except Exception as e:self.status.setText(str(e))
 def reject(self):
  if self.jobs:self.status.setText('正在连接，请等待测试结束后关闭。');return
  super().reject()
